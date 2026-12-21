use std::collections::HashMap;

pub fn esc(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

/// Lightweight flat JSON object parser for API request payloads (strings, bools, numbers).
pub fn parse_flat_object(input: &str) -> HashMap<String, String> {
    let mut map = HashMap::new();
    let bytes = input.as_bytes();
    let mut i = 0;
    let n = bytes.len();

    let skip_ws = |idx: &mut usize| {
        while *idx < n && matches!(bytes[*idx], b' ' | b'\n' | b'\r' | b'\t') {
            *idx += 1;
        }
    };

    let parse_str = |idx: &mut usize| -> Option<String> {
        if *idx >= n || bytes[*idx] != b'"' {
            return None;
        }
        *idx += 1;
        let mut s = String::new();
        while *idx < n {
            let b = bytes[*idx];
            *idx += 1;
            if b == b'"' {
                return Some(s);
            }
            if b == b'\\' && *idx < n {
                let esc = bytes[*idx];
                *idx += 1;
                match esc {
                    b'"' => s.push('"'),
                    b'\\' => s.push('\\'),
                    b'/' => s.push('/'),
                    b'n' => s.push('\n'),
                    b'r' => s.push('\r'),
                    b't' => s.push('\t'),
                    other => s.push(other as char),
                }
            } else {
                // Handle UTF-8 multi-byte characters cleanly
                let start = *idx - 1;
                let rest = &input[start..];
                if let Some(ch) = rest.chars().next() {
                    s.push(ch);
                    *idx = start + ch.len_utf8();
                }
            }
        }
        None
    };

    skip_ws(&mut i);
    if i >= n || bytes[i] != b'{' {
        return map;
    }
    i += 1;

    loop {
        skip_ws(&mut i);
        if i >= n || bytes[i] == b'}' {
            break;
        }
        let key = match parse_str(&mut i) {
            Some(k) => k,
            None => break,
        };
        skip_ws(&mut i);
        if i >= n || bytes[i] != b':' {
            break;
        }
        i += 1;
        skip_ws(&mut i);
        if i >= n {
            break;
        }
        let val = if bytes[i] == b'"' {
            parse_str(&mut i).unwrap_or_default()
        } else {
            let start = i;
            while i < n && !matches!(bytes[i], b',' | b'}' | b' ' | b'\n' | b'\r' | b'\t') {
                i += 1;
            }
            input[start..i].to_string()
        };
        map.insert(key, val);
        skip_ws(&mut i);
        if i < n && bytes[i] == b',' {
            i += 1;
        }
    }
    map
}

pub fn url_decode(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        match bytes[i] {
            b'+' => {
                out.push(b' ');
                i += 1;
            }
            b'%' if i + 2 < bytes.len() => {
                if let Ok(hex) = std::str::from_utf8(&bytes[i + 1..i + 3]) {
                    if let Ok(val) = u8::from_str_radix(hex, 16) {
                        out.push(val);
                        i += 3;
                        continue;
                    }
                }
                out.push(b'%');
                i += 1;
            }
            b => {
                out.push(b);
                i += 1;
            }
        }
    }
    String::from_utf8_lossy(&out).into_owned()
}

pub fn parse_query(query: &str) -> HashMap<String, String> {
    let mut map = HashMap::new();
    for pair in query.split('&') {
        if pair.is_empty() {
            continue;
        }
        if let Some((k, v)) = pair.split_once('=') {
            map.insert(url_decode(k), url_decode(v));
        } else {
            map.insert(url_decode(pair), String::new());
        }
    }
    map
}
