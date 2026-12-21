use crate::json::esc;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

const SKIP_DIRS: &[&str] = &[".git", "node_modules", "target", ".cache", "__pycache__", "dist", "build"];

#[derive(Debug, Clone)]
pub struct FileEntry {
    pub name: String,
    pub path: String,
    pub is_dir: bool,
    pub size: u64,
    pub modified: u64,
    pub permissions: String,
    pub extension: String,
    pub hidden: bool,
}

impl FileEntry {
    pub fn to_json(&self) -> String {
        format!(
            "{{\"name\":{},\"path\":{},\"is_dir\":{},\"size\":{},\"modified\":{},\"permissions\":{},\"extension\":{},\"hidden\":{}}}",
            esc(&self.name),
            esc(&self.path),
            self.is_dir,
            self.size,
            self.modified,
            esc(&self.permissions),
            esc(&self.extension),
            self.hidden
        )
    }
}

fn fmt_mode(mode: u32, is_dir: bool) -> String {
    let mut s = String::with_capacity(10);
    s.push(if is_dir { 'd' } else { '-' });
    for shift in [6, 3, 0] {
        let bits = (mode >> shift) & 7;
        s.push(if bits & 4 != 0 { 'r' } else { '-' });
        s.push(if bits & 2 != 0 { 'w' } else { '-' });
        s.push(if bits & 1 != 0 { 'x' } else { '-' });
    }
    s
}

fn mtime_secs(meta: &fs::Metadata) -> u64 {
    meta.modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

pub fn expand_path(raw: &str) -> PathBuf {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed == "~" {
        return default_home();
    }
    if let Some(rest) = trimmed.strip_prefix("~/") {
        return default_home().join(rest);
    }
    PathBuf::from(trimmed)
}

pub fn default_home() -> PathBuf {
    if let Ok(custom) = std::env::var("AETHER_FILES_HOME") {
        if !custom.trim().is_empty() {
            return PathBuf::from(custom);
        }
    }
    std::env::var("HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from("/"))
}

pub fn list_dir(raw_path: &str, sort: &str, desc: bool, show_hidden: bool) -> Result<String, String> {
    let t0 = Instant::now();
    let p = expand_path(raw_path);
    let canon = fs::canonicalize(&p).unwrap_or(p);
    let rd = fs::read_dir(&canon).map_err(|e| format!("Verzeichnis nicht lesbar: {}", e))?;

    let mut entries = Vec::new();
    let mut total_size: u64 = 0;

    for item in rd.flatten() {
        let name = item.file_name().to_string_lossy().into_owned();
        let hidden = name.starts_with('.');
        if hidden && !show_hidden {
            continue;
        }
        let path = item.path();
        let meta = match fs::symlink_metadata(&path) {
            Ok(m) => m,
            Err(_) => continue,
        };
        let is_dir = meta.is_dir() || (meta.file_type().is_symlink() && fs::metadata(&path).map(|m| m.is_dir()).unwrap_or(false));
        let size = if is_dir { 0 } else { meta.len() };
        total_size = total_size.saturating_add(size);
        let extension = if is_dir {
            String::new()
        } else {
            path.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase()
        };
        entries.push(FileEntry {
            name,
            path: path.to_string_lossy().into_owned(),
            is_dir,
            size,
            modified: mtime_secs(&meta),
            permissions: fmt_mode(meta.permissions().mode(), is_dir),
            extension,
            hidden,
        });
    }

    entries.sort_by(|a, b| {
        // Directories always first
        match (a.is_dir, b.is_dir) {
            (true, false) => return std::cmp::Ordering::Less,
            (false, true) => return std::cmp::Ordering::Greater,
            _ => {}
        }
        let ord = match sort {
            "size" => a.size.cmp(&b.size).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())),
            "date" => a.modified.cmp(&b.modified).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())),
            "type" => a.extension.cmp(&b.extension).then_with(|| a.name.to_lowercase().cmp(&b.name.to_lowercase())),
            _ => a.name.to_lowercase().cmp(&b.name.to_lowercase()),
        };
        if desc { ord.reverse() } else { ord }
    });

    let elapsed_us = t0.elapsed().as_micros();
    let parent = canon.parent().map(|pp| pp.to_string_lossy().into_owned()).unwrap_or_default();
    let items_json: Vec<String> = entries.iter().map(FileEntry::to_json).collect();

    Ok(format!(
        "{{\"ok\":true,\"path\":{},\"parent\":{},\"elapsed_us\":{},\"total_size\":{},\"count\":{},\"entries\":[{}]}}",
        esc(&canon.to_string_lossy()),
        esc(&parent),
        elapsed_us,
        total_size,
        entries.len(),
        items_json.join(",")
    ))
}

fn fuzzy_score(name_lower: &str, q_lower: &str) -> Option<i32> {
    if name_lower == q_lower {
        return Some(1000);
    }
    if name_lower.starts_with(q_lower) {
        return Some(800 - (name_lower.len() as i32));
    }
    if let Some(pos) = name_lower.find(q_lower) {
        return Some(600 - (pos as i32) * 2);
    }
    // Subsequence fuzzy match
    let mut qi = q_lower.chars().peekable();
    let mut score = 200;
    for ch in name_lower.chars() {
        if let Some(&qch) = qi.peek() {
            if ch == qch {
                qi.next();
                score += 10;
            }
        }
    }
    if qi.peek().is_none() { Some(score) } else { None }
}

pub fn fuzzy_search(raw_root: &str, query: &str, limit: usize) -> Result<String, String> {
    let t0 = Instant::now();
    let q = query.trim().to_lowercase();
    if q.is_empty() {
        return Ok("{\"ok\":true,\"elapsed_us\":0,\"count\":0,\"entries\":[]}".to_string());
    }
    let root = expand_path(raw_root);
    let canon = fs::canonicalize(&root).unwrap_or(root);
    let mut stack = vec![(canon.clone(), 0usize)];
    let mut hits: Vec<(i32, FileEntry)> = Vec::new();
    let max_depth = 8usize;

    while let Some((dir, depth)) = stack.pop() {
        if depth > max_depth || hits.len() >= limit * 4 {
            continue;
        }
        let rd = match fs::read_dir(&dir) {
            Ok(r) => r,
            Err(_) => continue,
        };
        for item in rd.flatten() {
            let name = item.file_name().to_string_lossy().into_owned();
            let path = item.path();
            let meta = match fs::symlink_metadata(&path) {
                Ok(m) => m,
                Err(_) => continue,
            };
            let is_dir = meta.is_dir();
            if is_dir && SKIP_DIRS.contains(&name.as_str()) {
                continue;
            }
            if is_dir && depth < max_depth {
                stack.push((path.clone(), depth + 1));
            }
            if let Some(score) = fuzzy_score(&name.to_lowercase(), &q) {
                let ext = if is_dir { String::new() } else { path.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase() };
                hits.push((
                    score,
                    FileEntry {
                        hidden: name.starts_with('.'),
                        name,
                        path: path.to_string_lossy().into_owned(),
                        is_dir,
                        size: if is_dir { 0 } else { meta.len() },
                        modified: mtime_secs(&meta),
                        permissions: fmt_mode(meta.permissions().mode(), is_dir),
                        extension: ext,
                    },
                ));
            }
        }
    }

    hits.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.name.to_lowercase().cmp(&b.1.name.to_lowercase())));
    hits.truncate(limit);
    let items_json: Vec<String> = hits.iter().map(|(_, e)| e.to_json()).collect();
    Ok(format!(
        "{{\"ok\":true,\"root\":{},\"query\":{},\"elapsed_us\":{},\"count\":{},\"entries\":[{}]}}",
        esc(&canon.to_string_lossy()),
        esc(query),
        t0.elapsed().as_micros(),
        hits.len(),
        items_json.join(",")
    ))
}

pub fn create_folder(parent: &str, name: &str) -> Result<String, String> {
    let clean = name.trim();
    if clean.is_empty() || clean.contains('/') || clean == "." || clean == ".." {
        return Err("Ungültiger Ordnername".into());
    }
    let target = expand_path(parent).join(clean);
    fs::create_dir(&target).map_err(|e| format!("Ordner konnte nicht erstellt werden: {}", e))?;
    Ok(format!("{{\"ok\":true,\"path\":{}}}", esc(&target.to_string_lossy())))
}

pub fn rename_entry(path: &str, new_name: &str) -> Result<String, String> {
    let clean = new_name.trim();
    if clean.is_empty() || clean.contains('/') || clean == "." || clean == ".." {
        return Err("Ungültiger neuer Name".into());
    }
    let src = expand_path(path);
    let parent = src.parent().ok_or("Kein Elternverzeichnis")?;
    let dst = parent.join(clean);
    fs::rename(&src, &dst).map_err(|e| format!("Umbenennen fehlgeschlagen: {}", e))?;
    Ok(format!("{{\"ok\":true,\"path\":{}}}", esc(&dst.to_string_lossy())))
}

fn copy_recursive(src: &Path, dst: &Path) -> Result<(), String> {
    let meta = fs::metadata(src).map_err(|e| e.to_string())?;
    if meta.is_dir() {
        fs::create_dir_all(dst).map_err(|e| e.to_string())?;
        for entry in fs::read_dir(src).map_err(|e| e.to_string())?.flatten() {
            copy_recursive(&entry.path(), &dst.join(entry.file_name()))?;
        }
    } else {
        if let Some(p) = dst.parent() {
            fs::create_dir_all(p).map_err(|e| e.to_string())?;
        }
        fs::copy(src, dst).map_err(|e| e.to_string())?;
    }
    Ok(())
}

pub fn copy_entry(src_raw: &str, dst_dir_raw: &str) -> Result<String, String> {
    let src = expand_path(src_raw);
    let fname = src.file_name().ok_or("Ungültiger Quellpfad")?;
    let mut dst = expand_path(dst_dir_raw).join(fname);
    if dst.exists() {
        let stem = src.file_stem().and_then(|s| s.to_str()).unwrap_or("kopie");
        let ext = src.extension().and_then(|e| e.to_str()).map(|e| format!(".{}", e)).unwrap_or_default();
        dst = expand_path(dst_dir_raw).join(format!("{} (Kopie){}", stem, ext));
    }
    copy_recursive(&src, &dst)?;
    Ok(format!("{{\"ok\":true,\"path\":{}}}", esc(&dst.to_string_lossy())))
}

pub fn move_entry(src_raw: &str, dst_dir_raw: &str) -> Result<String, String> {
    let src = expand_path(src_raw);
    let fname = src.file_name().ok_or("Ungültiger Quellpfad")?;
    let dst = expand_path(dst_dir_raw).join(fname);
    if fs::rename(&src, &dst).is_err() {
        copy_recursive(&src, &dst)?;
        if src.is_dir() {
            fs::remove_dir_all(&src).map_err(|e| e.to_string())?;
        } else {
            fs::remove_file(&src).map_err(|e| e.to_string())?;
        }
    }
    Ok(format!("{{\"ok\":true,\"path\":{}}}", esc(&dst.to_string_lossy())))
}

pub fn trash_entry(path_raw: &str) -> Result<String, String> {
    let src = expand_path(path_raw);
    if !src.exists() {
        return Err("Pfad existiert nicht".into());
    }
    let home = std::env::var("HOME").map(PathBuf::from).unwrap_or_else(|_| default_home());
    let trash_files = home.join(".local/share/Trash/files");
    let trash_info = home.join(".local/share/Trash/info");
    fs::create_dir_all(&trash_files).map_err(|e| e.to_string())?;
    fs::create_dir_all(&trash_info).map_err(|e| e.to_string())?;

    let base_name = src.file_name().ok_or("Ungültiger Dateiname")?.to_string_lossy().into_owned();
    let mut target_name = base_name.clone();
    if trash_files.join(&target_name).exists() {
        let ts = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0);
        target_name = format!("{}.{}", base_name, ts);
    }
    let dst = trash_files.join(&target_name);
    if fs::rename(&src, &dst).is_err() {
        copy_recursive(&src, &dst)?;
        if src.is_dir() {
            fs::remove_dir_all(&src).map_err(|e| e.to_string())?;
        } else {
            fs::remove_file(&src).map_err(|e| e.to_string())?;
        }
    }
    let info_body = format!("[Trash Info]\nPath={}\n", src.to_string_lossy());
    let _ = fs::write(trash_info.join(format!("{}.trashinfo", target_name)), info_body);
    Ok(format!("{{\"ok\":true,\"trashed_to\":{}}}", esc(&dst.to_string_lossy())))
}

pub fn delete_permanent(path_raw: &str, confirm: bool) -> Result<String, String> {
    if !confirm {
        return Err("Endgültiges Löschen erfordert confirm=true".into());
    }
    let target = expand_path(path_raw);
    if !target.exists() {
        return Err("Pfad existiert nicht".into());
    }
    if target.is_dir() {
        fs::remove_dir_all(&target).map_err(|e| format!("Löschen fehlgeschlagen: {}", e))?;
    } else {
        fs::remove_file(&target).map_err(|e| format!("Löschen fehlgeschlagen: {}", e))?;
    }
    Ok(format!("{{\"ok\":true,\"deleted\":{}}}", esc(&target.to_string_lossy())))
}

pub fn preview_file(path_raw: &str, max_bytes: usize) -> Result<String, String> {
    let p = expand_path(path_raw);
    let meta = fs::metadata(&p).map_err(|e| format!("Datei nicht lesbar: {}", e))?;
    if meta.is_dir() {
        let count = fs::read_dir(&p).map(|r| r.count()).unwrap_or(0);
        return Ok(format!(
            "{{\"ok\":true,\"kind\":\"dir\",\"path\":{},\"items\":{},\"modified\":{},\"permissions\":{}}}",
            esc(&p.to_string_lossy()),
            count,
            mtime_secs(&meta),
            esc(&fmt_mode(meta.permissions().mode(), true))
        ));
    }

    let ext = p.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase();
    let is_image = matches!(ext.as_str(), "png" | "jpg" | "jpeg" | "webp" | "gif" | "svg");
    if is_image {
        return Ok(format!(
            "{{\"ok\":true,\"kind\":\"image\",\"path\":{},\"size\":{},\"modified\":{},\"permissions\":{},\"extension\":{}}}",
            esc(&p.to_string_lossy()),
            meta.len(),
            mtime_secs(&meta),
            esc(&fmt_mode(meta.permissions().mode(), false)),
            esc(&ext)
        ));
    }

    let bytes = fs::read(&p).map_err(|e| format!("Lesefehler: {}", e))?;
    let slice = &bytes[..bytes.len().min(max_bytes)];
    let is_binary = slice.iter().take(1024).any(|&b| b == 0);
    if is_binary {
        return Ok(format!(
            "{{\"ok\":true,\"kind\":\"binary\",\"path\":{},\"size\":{},\"modified\":{},\"permissions\":{},\"extension\":{}}}",
            esc(&p.to_string_lossy()),
            meta.len(),
            mtime_secs(&meta),
            esc(&fmt_mode(meta.permissions().mode(), false)),
            esc(&ext)
        ));
    }

    let text = String::from_utf8_lossy(slice);
    Ok(format!(
        "{{\"ok\":true,\"kind\":\"text\",\"path\":{},\"size\":{},\"modified\":{},\"permissions\":{},\"extension\":{},\"truncated\":{},\"content\":{}}}",
        esc(&p.to_string_lossy()),
        meta.len(),
        mtime_secs(&meta),
        esc(&fmt_mode(meta.permissions().mode(), false)),
        esc(&ext),
        bytes.len() > max_bytes,
        esc(&text)
    ))
}

pub fn disk_usage(path: &Path) -> String {
    let out = Command::new("df")
        .args(["-B1", "--output=target,size,used,avail,pcent"])
        .arg(path)
        .output();
    if let Ok(o) = out {
        if o.status.success() {
            let txt = String::from_utf8_lossy(&o.stdout);
            if let Some(line) = txt.lines().nth(1) {
                let parts: Vec<&str> = line.split_whitespace().collect();
                if parts.len() >= 5 {
                    let total: u64 = parts[1].parse().unwrap_or(0);
                    let used: u64 = parts[2].parse().unwrap_or(0);
                    let avail: u64 = parts[3].parse().unwrap_or(0);
                    let pct: u32 = parts[4].trim_end_matches('%').parse().unwrap_or(0);
                    return format!(
                        "{{\"label\":\"Aether OS (LUKS2)\",\"mount\":{},\"total_bytes\":{},\"used_bytes\":{},\"avail_bytes\":{},\"percent\":{}}}",
                        esc(parts[0]), total, used, avail, pct
                    );
                }
            }
        }
    }
    "{\"label\":\"Aether OS (LUKS2)\",\"mount\":\"/\",\"total_bytes\":0,\"used_bytes\":0,\"avail_bytes\":0,\"percent\":0}".to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_workspace(tag: &str) -> PathBuf {
        let ts = SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_nanos();
        let dir = std::env::temp_dir().join(format!("aether-files-test-{}-{}", tag, ts));
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn test_list_sort_and_search() {
        let root = temp_workspace("list");
        fs::create_dir_all(root.join("Projekte")).unwrap();
        fs::write(root.join("recipe.yml"), "name: aether-os\n").unwrap();
        fs::write(root.join("notes.txt"), "hello world").unwrap();
        fs::write(root.join(".hidden"), "secret").unwrap();

        let out = list_dir(root.to_str().unwrap(), "name", false, false).unwrap();
        assert!(out.contains("\"count\":3"));
        assert!(!out.contains(".hidden"));
        // Directory appears before files
        assert!(out.find("Projekte").unwrap() < out.find("notes.txt").unwrap());

        let s = fuzzy_search(root.to_str().unwrap(), "rcp", 10).unwrap();
        assert!(s.contains("recipe.yml"));

        fs::remove_dir_all(&root).unwrap();
    }

    #[test]
    fn test_file_ops_and_delete_guard() {
        let root = temp_workspace("ops");
        create_folder(root.to_str().unwrap(), "Docs").unwrap();
        let file = root.join("demo.txt");
        fs::write(&file, "Aether OS Phase 4").unwrap();

        // Preview works
        let prev = preview_file(file.to_str().unwrap(), 4096).unwrap();
        assert!(prev.contains("\"kind\":\"text\""));
        assert!(prev.contains("Aether OS Phase 4"));

        // Rename works
        rename_entry(file.to_str().unwrap(), "renamed.txt").unwrap();
        let renamed = root.join("renamed.txt");
        assert!(renamed.exists());

        // Copy & Move work
        let docs = root.join("Docs");
        copy_entry(renamed.to_str().unwrap(), docs.to_str().unwrap()).unwrap();
        assert!(docs.join("renamed.txt").exists());

        // Delete guard rejects confirm=false
        let denied = delete_permanent(renamed.to_str().unwrap(), false);
        assert!(denied.is_err());
        assert!(renamed.exists());

        // Delete guard allows confirm=true
        delete_permanent(renamed.to_str().unwrap(), true).unwrap();
        assert!(!renamed.exists());

        fs::remove_dir_all(&root).unwrap();
    }
}
