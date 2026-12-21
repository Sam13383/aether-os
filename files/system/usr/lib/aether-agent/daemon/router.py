"""Hybrider OpenAI-kompatibler LLM-Router (lokales On-Demand llama-server + Cloud-API) & Agent-Loop."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Any, Awaitable, Callable

import aiohttp

from tools import TOOL_SCHEMAS, execute_tool, tool_requires_confirmation


class AgentRunner:
    def __init__(
        self,
        emit: Callable[[dict[str, Any]], Awaitable[None]],
        *,
        sessions: Any = None,
        audit_log: Any = None,
        memory_store: Any = None,
    ) -> None:
        self._emit = emit
        self._sessions = sessions
        self._audit = audit_log
        self._memory = memory_store
        self.active_task: asyncio.Task[None] | None = None
        self.active_run_id: str | None = None
        self.active_session_id: str | None = None
        self.active_procs: set[asyncio.subprocess.Process] = set()
        self.pending_confirmations: dict[str, asyncio.Future[bool]] = {}
        self.history: list[dict[str, Any]] = []

    @property
    def is_running(self) -> bool:
        return self.active_task is not None and not self.active_task.done()

    def resolve_confirmation(self, action_id: str, approved: bool) -> bool:
        fut = self.pending_confirmations.pop(action_id, None)
        if fut and not fut.done():
            fut.set_result(approved)
            return True
        return False

    async def stop(self) -> bool:
        was_running = self.is_running
        for action_id, fut in list(self.pending_confirmations.items()):
            if not fut.done():
                fut.set_result(False)
            self.pending_confirmations.pop(action_id, None)
        for proc in list(self.active_procs):
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        if self.active_task and not self.active_task.done():
            self.active_task.cancel()
            try:
                await self.active_task
            except asyncio.CancelledError:
                pass
        if was_running:
            await self._emit({"type": "stopped", "run_id": self.active_run_id, "session_id": self.active_session_id})
        self.active_run_id = None
        return was_running

    async def _call_llm(self, cfg: dict[str, Any], messages: list[dict[str, Any]]) -> dict[str, Any]:
        mode = cfg.get("mode", "local")
        if mode == "cloud":
            base_url = str(cfg.get("cloud_base_url", "https://api.openai.com/v1")).rstrip("/")
            model = str(cfg.get("cloud_model", "gpt-4o-mini"))
            api_key = str(cfg.get("cloud_api_key", ""))
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
        else:
            base_url = str(cfg.get("local_url", "http://127.0.0.1:11435/v1")).rstrip("/")
            model = str(cfg.get("local_model", "local-model"))
            headers = {"Content-Type": "application/json"}

        payload = {
            "model": model,
            "messages": messages,
            "tools": TOOL_SCHEMAS,
            "tool_choice": "auto",
            "temperature": 0.2,
        }

        timeout = aiohttp.ClientTimeout(total=180)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(f"{base_url}/chat/completions", headers=headers, json=payload) as resp:
                text = await resp.text()
                if resp.status >= 400:
                    raise RuntimeError(f"LLM-Fehler ({resp.status}): {text[:400]}")
                return json.loads(text)

    async def _run_loop(
        self,
        run_id: str,
        prompt: str,
        cfg: dict[str, Any],
        context: dict[str, Any],
        session_id: str | None = None,
    ) -> None:
        mode = cfg.get("mode", "local")
        ctx_line = (
            f"Aktives Fenster: {context.get('active_window') or 'unbekannt'} | "
            f"Zwischenablage: {context.get('clipboard_preview') or 'leer'}"
        )
        mem_text = self._memory.prompt_summary() if self._memory else ""
        sys_parts = [cfg.get("system_prompt", ""), f"Live-Kontext: {ctx_line}"]
        if mem_text:
            sys_parts.append(f"Gespeichertes Wissen (Memory):\n{mem_text}")

        prior_msgs = self.history[-12:]
        if session_id and self._sessions:
            ses = self._sessions.get_session(session_id)
            if ses:
                prior_msgs = [
                    {"role": m["role"], "content": m["text"]}
                    for m in ses.get("messages", [])[-12:]
                    if m.get("role") in ("user", "assistant")
                ]
            self._sessions.append_message(session_id, "user", prompt)

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": "\n\n".join(sys_parts)},
            *prior_msgs,
            {"role": "user", "content": prompt},
        ]
        step_labels: list[str] = []

        try:
            await self._emit({
                "type": "step",
                "run_id": run_id,
                "session_id": session_id,
                "step_id": f"{run_id}-think",
                "label": f"Kontext & Modell ({'Lokal · RTX 3070' if mode == 'local' else 'Cloud'}) werden abgefragt …",
                "status": "running",
            })

            final_text = ""
            for turn in range(12):
                data = await self._call_llm(cfg, messages)
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                tool_calls = msg.get("tool_calls") or []
                content = msg.get("content") or ""

                if turn == 0:
                    await self._emit({
                        "type": "step",
                        "run_id": run_id,
                        "session_id": session_id,
                        "step_id": f"{run_id}-think",
                        "label": f"Antwort vom {'lokalen llama-server' if mode == 'local' else 'Cloud-Modell'} erhalten",
                        "status": "done",
                    })

                if not tool_calls:
                    final_text = content
                    if final_text:
                        await self._emit({"type": "delta", "run_id": run_id, "session_id": session_id, "text": final_text})
                    break

                messages.append(msg)
                for tc in tool_calls:
                    tc_id = tc.get("id") or uuid.uuid4().hex[:8]
                    fn = tc.get("function") or {}
                    tool_name = fn.get("name", "")
                    raw_args = fn.get("arguments", "{}")
                    try:
                        args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                    except json.JSONDecodeError:
                        args = {}

                    step_id = f"{run_id}-{tc_id}"
                    needs_confirm, reason = tool_requires_confirmation(tool_name, args)
                    decision = "autonomous"
                    if needs_confirm:
                        action_id = uuid.uuid4().hex[:10]
                        fut: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
                        self.pending_confirmations[action_id] = fut
                        if self._audit:
                            self._audit.record(
                                tool=tool_name, args=args, status="pending",
                                decision="pending", reason=reason, session_id=session_id,
                            )
                        await self._emit({
                            "type": "confirm_required",
                            "run_id": run_id,
                            "session_id": session_id,
                            "action_id": action_id,
                            "tool": tool_name,
                            "args": args,
                            "reason": reason,
                        })
                        approved = await fut
                        decision = "approved" if approved else "denied"
                        if not approved:
                            result = {"ok": False, "denied_by_user": True, "reason": "Nutzer hat Löschvorgang abgelehnt"}
                            if self._audit:
                                self._audit.record(
                                    tool=tool_name, args=args, status="denied",
                                    decision="denied", reason=reason, session_id=session_id,
                                )
                            await self._emit({
                                "type": "step",
                                "run_id": run_id,
                                "session_id": session_id,
                                "step_id": step_id,
                                "label": f"Abgebrochen (nicht bestätigt): {tool_name}",
                                "status": "error",
                            })
                            messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps(result, ensure_ascii=False)})
                            continue

                    label = f"{tool_name}({', '.join(f'{k}={str(v)[:36]}' for k, v in args.items())})"
                    step_labels.append(label)
                    await self._emit({
                        "type": "step",
                        "run_id": run_id,
                        "session_id": session_id,
                        "step_id": step_id,
                        "label": label,
                        "status": "running",
                    })
                    t0 = time.monotonic()
                    result = await execute_tool(tool_name, args, active_procs=self.active_procs)
                    dur_ms = int((time.monotonic() - t0) * 1000)
                    status = "done" if result.get("ok") else "error"

                    trace = {
                        "id": step_id,
                        "tool": tool_name,
                        "args": args,
                        "result": result,
                        "duration_ms": dur_ms,
                        "status": status,
                    }
                    if session_id and self._sessions:
                        self._sessions.append_trace(session_id, trace)
                    if self._audit:
                        self._audit.record(
                            tool=tool_name, args=args, status=status,
                            duration_ms=dur_ms, decision=decision, reason=reason, session_id=session_id,
                        )
                    await self._emit({
                        "type": "tool_trace",
                        "run_id": run_id,
                        "session_id": session_id,
                        "trace": trace,
                    })
                    await self._emit({
                        "type": "step",
                        "run_id": run_id,
                        "session_id": session_id,
                        "step_id": step_id,
                        "label": f"{tool_name} ({dur_ms} ms)",
                        "status": status,
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc_id,
                        "content": json.dumps(result, ensure_ascii=False)[:12000],
                    })

            self.history.append({"role": "user", "content": prompt})
            self.history.append({"role": "assistant", "content": final_text})
            self.history = self.history[-24:]
            if session_id and self._sessions and final_text:
                self._sessions.append_message(session_id, "assistant", final_text, step_labels=step_labels)
            await self._emit({"type": "done", "run_id": run_id, "session_id": session_id, "text": final_text})
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            err_text = f"Fehler: {exc}"
            if session_id and self._sessions:
                self._sessions.append_message(session_id, "assistant", err_text, step_labels=step_labels)
            await self._emit({
                "type": "step",
                "run_id": run_id,
                "session_id": session_id,
                "step_id": f"{run_id}-err",
                "label": err_text,
                "status": "error",
            })
            await self._emit({"type": "done", "run_id": run_id, "session_id": session_id, "text": err_text, "error": True})
        finally:
            self.active_run_id = None

    async def start_prompt(
        self,
        prompt: str,
        cfg: dict[str, Any],
        context: dict[str, Any],
        *,
        session_id: str | None = None,
    ) -> str:
        if self.is_running:
            await self.stop()
        run_id = uuid.uuid4().hex[:10]
        self.active_run_id = run_id
        self.active_session_id = session_id
        self.active_task = asyncio.create_task(self._run_loop(run_id, prompt, cfg, context, session_id))
        return run_id
