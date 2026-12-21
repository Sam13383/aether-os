use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    LogicalSize, Manager, WebviewWindow,
};

#[tauri::command]
fn get_daemon_url() -> String {
    std::env::var("AETHER_AGENT_URL").unwrap_or_else(|_| "http://127.0.0.1:11436".to_string())
}

#[tauri::command]
fn toggle_overlay(app: tauri::AppHandle) -> Result<bool, String> {
    if let Some(win) = app.get_webview_window("overlay") {
        let visible = win.is_visible().map_err(|e| e.to_string())?;
        if visible {
            win.hide().map_err(|e| e.to_string())?;
            Ok(false)
        } else {
            win.show().map_err(|e| e.to_string())?;
            win.set_focus().map_err(|e| e.to_string())?;
            Ok(true)
        }
    } else {
        Ok(false)
    }
}

#[tauri::command]
fn open_harness_app(app: tauri::AppHandle) -> Result<(), String> {
    if let Some(win) = app.get_webview_window("harness") {
        win.show().map_err(|e| e.to_string())?;
        win.unminimize().map_err(|e| e.to_string())?;
        win.set_focus().map_err(|e| e.to_string())?;
    }
    Ok(())
}

#[tauri::command]
fn set_drawer_expanded(window: WebviewWindow, expanded: bool) -> Result<(), String> {
    if window.label() != "overlay" {
        return Ok(());
    }
    let size = if expanded {
        LogicalSize::new(980.0, 620.0)
    } else {
        LogicalSize::new(780.0, 158.0)
    };
    window.set_size(size).map_err(|e| e.to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let start_overlay = std::env::args().any(|a| a == "--overlay");

    tauri::Builder::default()
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .invoke_handler(tauri::generate_handler![
            get_daemon_url,
            toggle_overlay,
            open_harness_app,
            set_drawer_expanded
        ])
        .setup(move |app| {
            if start_overlay {
                if let Some(h) = app.get_webview_window("harness") {
                    let _ = h.hide();
                }
                if let Some(o) = app.get_webview_window("overlay") {
                    let _ = o.show();
                    let _ = o.set_focus();
                }
            }

            let harness_item = MenuItem::with_id(app, "harness", "Aether Harness App öffnen", true, None::<&str>)?;
            let overlay_item = MenuItem::with_id(app, "overlay", "Schnell-Overlay (Meta+Space)", true, None::<&str>)?;
            let quit_item = MenuItem::with_id(app, "quit", "Beenden", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&harness_item, &overlay_item, &quit_item])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "harness" => {
                        let _ = open_harness_app(app.clone());
                    }
                    "overlay" => {
                        let _ = toggle_overlay(app.clone());
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Fehler beim Starten der Aether Agent UI");
}
