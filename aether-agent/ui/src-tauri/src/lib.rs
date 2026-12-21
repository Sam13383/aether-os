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
fn toggle_overlay(window: WebviewWindow) -> Result<bool, String> {
    let visible = window.is_visible().map_err(|e| e.to_string())?;
    if visible {
        window.hide().map_err(|e| e.to_string())?;
        Ok(false)
    } else {
        window.show().map_err(|e| e.to_string())?;
        window.set_focus().map_err(|e| e.to_string())?;
        Ok(true)
    }
}

#[tauri::command]
fn set_drawer_expanded(window: WebviewWindow, expanded: bool) -> Result<(), String> {
    let size = if expanded {
        LogicalSize::new(980.0, 620.0)
    } else {
        LogicalSize::new(780.0, 158.0)
    };
    window.set_size(size).map_err(|e| e.to_string())
}

fn show_or_toggle(app: &tauri::AppHandle) {
    if let Some(win) = app.get_webview_window("main") {
        if win.is_visible().unwrap_or(false) {
            let _ = win.hide();
        } else {
            let _ = win.show();
            let _ = win.set_focus();
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .invoke_handler(tauri::generate_handler![
            get_daemon_url,
            toggle_overlay,
            set_drawer_expanded
        ])
        .setup(|app| {
            let open_item = MenuItem::with_id(app, "open", "Overlay öffnen (Meta+Space)", true, None::<&str>)?;
            let drawer_item = MenuItem::with_id(app, "drawer", "Side-Drawer umschalten", true, None::<&str>)?;
            let quit_item = MenuItem::with_id(app, "quit", "Beenden", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open_item, &drawer_item, &quit_item])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "open" => show_or_toggle(app),
                    "drawer" => {
                        if let Some(win) = app.get_webview_window("main") {
                            let _ = win.show();
                            let _ = win.eval("document.getElementById('drawerToggle')?.click()");
                        }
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
