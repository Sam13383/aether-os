mod fs_ops;
mod json;

use std::fs;
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::thread;

fn resolve_frontend_dir() -> Option<PathBuf> {
    if let Ok(env_dir) = std::env::var("AETHER_FILES_FRONTEND") {
        let p = PathBuf::from(env_dir);
        if p.join("index.html").is_file() {
            return Some(p);
        }
    }
    let candidates = [
        PathBuf::from("/usr/lib/aether-files/frontend"),
        PathBuf::from("/workspace/aether-os/aether-files/ui/frontend"),
        PathBuf::from("../ui/frontend"),
    ];
    for c in candidates {
        if c.join("index.html").is_file() {
            return Some(c);
        }
    }
    None
}

fn content_type(path: &Path) -> &'static str {
    match path.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase().as_str() {
        "html" => "text/html; charset=utf-8",
        "css" => "text/css; charset=utf-8",
        "js" => "application/javascript; charset=utf-8",
        "svg" => "image/svg+xml",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "webp" => "image/webp",
        "gif" => "image/gif",
        "json" => "application/json; charset=utf-8",
        _ => "application/octet-stream",
    }
}

fn write_response(stream: &mut TcpStream, status: &str, ctype: &str, body: &[u8]) {
    let header = format!(
        "HTTP/1.1 {}\r\nContent-Type: {}\r\nContent-Length: {}\r\nAccess-Control-Allow-Origin: *\r\nAccess-Control-Allow-Methods: GET, POST, OPTIONS\r\nAccess-Control-Allow-Headers: Content-Type\r\nConnection: close\r\n\r\n",
        status,
        ctype,
        body.len()
    );
    let _ = stream.write_all(header.as_bytes());
    let _ = stream.write_all(body);
    let _ = stream.flush();
}

fn write_json(stream: &mut TcpStream, status: &str, body: &str) {
    write_response(stream, status, "application/json; charset=utf-8", body.as_bytes());
}

fn handle_home() -> String {
    let home = fs_ops::default_home();
    let home_str = home.to_string_lossy().into_owned();
    let trash = std::env::var("HOME")
        .map(|h| format!("{}/.local/share/Trash/files", h))
        .unwrap_or_else(|_| format!("{}/.local/share/Trash/files", home_str));

    let favs = [
        ("Home", home_str.clone()),
        ("Downloads", format!("{}/Downloads", home_str)),
        ("Dokumente", format!("{}/Dokumente", home_str)),
        ("Projekte", format!("{}/Projekte", home_str)),
        ("Bilder", format!("{}/Bilder", home_str)),
        ("Papierkorb", trash),
    ];
    let fav_json: Vec<String> = favs
        .iter()
        .map(|(label, path)| {
            format!(
                "{{\"label\":{},\"path\":{},\"exists\":{}}}",
                json::esc(label),
                json::esc(path),
                Path::new(path).exists()
            )
        })
        .collect();
    let drive = fs_ops::disk_usage(&home);
    format!(
        "{{\"ok\":true,\"home\":{},\"favorites\":[{}],\"drives\":[{}]}}",
        json::esc(&home_str),
        fav_json.join(","),
        drive
    )
}

fn handle_client(mut stream: TcpStream, frontend: Option<PathBuf>) {
    let mut buf = vec![0u8; 65536];
    let n = match stream.read(&mut buf) {
        Ok(0) | Err(_) => return,
        Ok(n) => n,
    };
    let req = String::from_utf8_lossy(&buf[..n]);
    let mut lines = req.lines();
    let first = match lines.next() {
        Some(l) => l,
        None => return,
    };
    let parts: Vec<&str> = first.split_whitespace().collect();
    if parts.len() < 2 {
        return;
    }
    let method = parts[0];
    let full_target = parts[1];
    if method == "OPTIONS" {
        write_response(&mut stream, "204 No Content", "text/plain", b"");
        return;
    }

    let (route, query_str) = full_target.split_once('?').unwrap_or((full_target, ""));
    let query = json::parse_query(query_str);
    let body_str = req.split_once("\r\n\r\n").map(|(_, b)| b).unwrap_or("");
    let body = json::parse_flat_object(body_str);

    match (method, route) {
        ("GET", "/api/health") => {
            write_json(&mut stream, "200 OK", "{\"ok\":true,\"service\":\"aether-files-server\",\"version\":\"0.1.0\"}");
        }
        ("GET", "/api/home") => {
            write_json(&mut stream, "200 OK", &handle_home());
        }
        ("GET", "/api/list") => {
            let path = query.get("path").map(String::as_str).unwrap_or("~");
            let sort = query.get("sort").map(String::as_str).unwrap_or("name");
            let desc = query.get("desc").map(|v| v == "true").unwrap_or(false);
            let hidden = query.get("hidden").map(|v| v == "true").unwrap_or(false);
            match fs_ops::list_dir(path, sort, desc, hidden) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("GET", "/api/search") => {
            let root = query.get("root").map(String::as_str).unwrap_or("~");
            let q = query.get("q").map(String::as_str).unwrap_or("");
            match fs_ops::fuzzy_search(root, q, 120) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("GET", "/api/preview") => {
            let path = query.get("path").map(String::as_str).unwrap_or("");
            match fs_ops::preview_file(path, 65536) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("GET", "/api/raw") => {
            let path = query.get("path").map(String::as_str).unwrap_or("");
            let p = fs_ops::expand_path(path);
            match fs::read(&p) {
                Ok(bytes) => write_response(&mut stream, "200 OK", content_type(&p), &bytes),
                Err(_) => write_response(&mut stream, "404 Not Found", "text/plain", b"Not Found"),
            }
        }
        ("POST", "/api/mkdir") => {
            let parent = body.get("path").map(String::as_str).unwrap_or("~");
            let name = body.get("name").map(String::as_str).unwrap_or("");
            match fs_ops::create_folder(parent, name) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("POST", "/api/rename") => {
            let path = body.get("path").map(String::as_str).unwrap_or("");
            let name = body.get("name").map(String::as_str).unwrap_or("");
            match fs_ops::rename_entry(path, name) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("POST", "/api/copy") => {
            let src = body.get("src").map(String::as_str).unwrap_or("");
            let dst = body.get("dst").map(String::as_str).unwrap_or("");
            match fs_ops::copy_entry(src, dst) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("POST", "/api/move") => {
            let src = body.get("src").map(String::as_str).unwrap_or("");
            let dst = body.get("dst").map(String::as_str).unwrap_or("");
            match fs_ops::move_entry(src, dst) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("POST", "/api/trash") => {
            let path = body.get("path").map(String::as_str).unwrap_or("");
            match fs_ops::trash_entry(path) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("POST", "/api/delete") => {
            let path = body.get("path").map(String::as_str).unwrap_or("");
            let confirm = body.get("confirm").map(|v| v == "true").unwrap_or(false);
            match fs_ops::delete_permanent(path, confirm) {
                Ok(j) => write_json(&mut stream, "200 OK", &j),
                Err(e) => write_json(&mut stream, "400 Bad Request", &format!("{{\"ok\":false,\"error\":{}}}", json::esc(&e))),
            }
        }
        ("GET", _) => {
            if let Some(dir) = frontend {
                let rel = if route == "/" { "index.html" } else { route.trim_start_matches('/') };
                if !rel.contains("..") {
                    let fp = dir.join(rel);
                    if fp.is_file() {
                        if let Ok(bytes) = fs::read(&fp) {
                            write_response(&mut stream, "200 OK", content_type(&fp), &bytes);
                            return;
                        }
                    }
                }
            }
            write_response(&mut stream, "404 Not Found", "text/plain", b"Not Found");
        }
        _ => write_response(&mut stream, "405 Method Not Allowed", "text/plain", b"Method Not Allowed"),
    }
}

fn main() {
    let host = std::env::var("AETHER_FILES_HOST").unwrap_or_else(|_| "127.0.0.1".to_string());
    let port = std::env::var("AETHER_FILES_PORT").unwrap_or_else(|_| "11437".to_string());
    let addr = format!("{}:{}", host, port);
    let frontend = resolve_frontend_dir();
    let listener = TcpListener::bind(&addr).expect("Konnte aether-files-server Port nicht binden");
    eprintln!("[aether-files] listening on http://{}", addr);

    for stream in listener.incoming().flatten() {
        let fe = frontend.clone();
        thread::spawn(move || handle_client(stream, fe));
    }
}
