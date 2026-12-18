//! Native Windows entrypoint for Nya Battery Hub.
//!
//! The Astra Rust builder intentionally packages only the native executable,
//! UI and metadata. The Python implementation and BatteryHub collector are
//! embedded in this executable and unpacked into a private temporary
//! directory before the normal Python entrypoint is started.

use std::env;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode};

include!(concat!(env!("OUT_DIR"), "/embedded_runtime.rs"));

const FILES: &[(&str, &[u8])] = &[
    ("src/__init__.py", include_bytes!("../src/__init__.py")),
    ("src/alerts.py", include_bytes!("../src/alerts.py")),
    ("src/devices.py", include_bytes!("../src/devices.py")),
    ("src/history.py", include_bytes!("../src/history.py")),
    ("src/plugin.py", include_bytes!("../src/plugin.py")),
    ("src/probe.ps1", include_bytes!("../src/probe.ps1")),
    ("src/taskbar.py", include_bytes!("../src/taskbar.py")),
    ("src/tray_model.py", include_bytes!("../src/tray_model.py")),
    (
        "src/tray_renderer.py",
        include_bytes!("../src/tray_renderer.py"),
    ),
    (
        "src/native/batteryhub-json.exe",
        include_bytes!("../src/native/batteryhub-json.exe"),
    ),
    (
        "src/native/batteryhub-source.tar",
        include_bytes!("../src/native/batteryhub-source.tar"),
    ),
    (
        "src/native/THIRD_PARTY.md",
        include_bytes!("../src/native/THIRD_PARTY.md"),
    ),
];

fn main() -> ExitCode {
    match run() {
        Ok(status) => status,
        Err(error) => {
            eprintln!("nya-akum native launcher: {error}");
            ExitCode::from(1)
        }
    }
}

fn run() -> io::Result<ExitCode> {
    let root = env::temp_dir().join(format!("nya-akum-{}", std::process::id()));
    if root.exists() {
        fs::remove_dir_all(&root)?;
    }
    for (relative, contents) in FILES {
        let path = root.join(relative);
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }
        fs::write(path, contents)?;
    }

    let runtime = root.join("runtime").join("site-packages");
    for (relative, contents) in EMBEDDED_RUNTIME {
        let path = runtime.join(relative);
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }
        fs::write(path, contents)?;
    }

    let python = find_python().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::NotFound,
            "Python 3 was not found. Install Python 3.11+ and astra-plugin-sdk==0.6.5, ".to_owned()
                + "or set NYA_AKUM_PYTHON to the Python executable",
        )
    })?;

    check_python(&python, &root, &runtime)?;

    let mut command = Command::new(&python);
    command
        .current_dir(&root)
        .args(["-m", "src.plugin"])
        .args(env::args().skip(1))
        .env("PYTHONPATH", python_path(&root, &runtime)?);

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000); // CREATE_NO_WINDOW
    }

    let status = command.status()?;
    let code = ExitCode::from(status.code().unwrap_or(1) as u8);
    if root.exists() {
        let _ = fs::remove_dir_all(&root);
    }
    Ok(code)
}

fn find_python() -> Option<PathBuf> {
    if let Some(value) = env::var_os("NYA_AKUM_PYTHON") {
        let path = PathBuf::from(value);
        if path.is_file() {
            return Some(path);
        }
    }

    // Astra's Windows runtime normally exposes `python` on PATH. Keep the
    // explicit override above for users with several Python installations.
    for candidate in ["python", "python3"] {
        let status = match Command::new(candidate)
            .args([
                "-c",
                "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)",
            ])
            .status()
        {
            Ok(status) => status,
            Err(_) => continue,
        };
        if status.success() {
            return Some(PathBuf::from(candidate));
        }
    }
    None
}

fn check_python(python: &Path, root: &Path, runtime: &Path) -> io::Result<()> {
    let script = concat!(
        "import sys; ",
        "from astra_plugin_sdk.capability_types import DesktopWidget; ",
        "raise SystemExit(0 if sys.version_info >= (3, 11) else 2)"
    );
    let mut command = Command::new(python);
    command.args(["-c", script]);
    command.env("PYTHONPATH", python_path(root, runtime)?);
    let output = command.output()?;
    if output.status.success() {
        return Ok(());
    }

    Err(io::Error::new(
        io::ErrorKind::NotFound,
        "A compatible astra-plugin-sdk was not found. Install dependencies with ".to_owned()
            + "python -m pip install -r requirements.lock, or set NYA_AKUM_PYTHON "
            + "to the Python executable of the plugin environment",
    ))
}

fn python_path(root: &Path, runtime: &Path) -> io::Result<std::ffi::OsString> {
    let paths = [runtime, root];
    Ok(env::join_paths(paths).map_err(|error| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            format!("invalid Python path: {error}"),
        )
    })?)
}
