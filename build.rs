use std::env;
use std::fs;
use std::path::{Path, PathBuf};

fn main() {
    let root = PathBuf::from("runtime/site-packages");
    println!("cargo:rerun-if-changed={}", root.display());

    let mut files = Vec::new();
    if root.is_dir() {
        collect(&root, &root, &mut files);
    }
    files.sort_by(|left, right| left.0.cmp(&right.0));

    let mut generated = String::from("pub static EMBEDDED_RUNTIME: &[(&str, &[u8])] = &[\n");
    for (relative, path) in files {
        generated.push_str(&format!(
            "    ({:?}, include_bytes!({:?})),\n",
            relative,
            path.canonicalize()
                .expect("canonicalize runtime file")
                .to_string_lossy()
                .to_string(),
        ));
    }
    generated.push_str("];\n");

    let out =
        PathBuf::from(env::var_os("OUT_DIR").expect("OUT_DIR is set")).join("embedded_runtime.rs");
    fs::write(out, generated).expect("write embedded runtime manifest");
}

fn collect(root: &Path, directory: &Path, files: &mut Vec<(String, PathBuf)>) {
    let mut entries: Vec<_> = fs::read_dir(directory)
        .expect("read runtime directory")
        .map(|entry| entry.expect("read runtime entry").path())
        .collect();
    entries.sort();

    for path in entries {
        if path.is_dir() {
            collect(root, &path, files);
        } else if path.is_file() && path.extension().is_none_or(|ext| ext != "pyc") {
            let relative = path
                .strip_prefix(root)
                .expect("runtime file is below runtime root")
                .to_string_lossy()
                .replace('\\', "/");
            files.push((relative, path));
        }
    }
}
