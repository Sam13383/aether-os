#[tauri::command]
fn get_files_server_url() -> String {
    std::env::var("AETHER_FILES_URL").unwrap_or_else(|_| "http://127.0.0.1:11437".to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_files_server_url])
        .run(tauri::generate_context!())
        .expect("Fehler beim Starten von Aether Files");
}
