use anyhow::Result;
use serde_json::json;
use sysinfo::{System, SystemExt};

use super::SystemInfo;

pub async fn collect_system_info() -> Result<SystemInfo> {
    let mut sys = System::new_all();
    sys.refresh_all();

    Ok(SystemInfo {
        hostname: get_hostname(&sys),
        os_version: get_os_version(&sys),
        antivirus_status: "N/A".to_string(), // macOS has XProtect but no easy API
        bitlocker_enabled: check_encryption_status().await?,
        firewall_enabled: check_firewall_status().await?,
        last_update_date: None, // Complex to get on macOS
        additional_data: json!({}),
    })
}

fn get_hostname(sys: &System) -> String {
    sys.host_name().unwrap_or_else(|| "Unknown".to_string())
}

fn get_os_version(sys: &System) -> String {
    format!(
        "{} {}",
        sys.name().unwrap_or_else(|| "Unknown".to_string()),
        sys.os_version().unwrap_or_else(|| "Unknown".to_string())
    )
}

async fn check_encryption_status() -> Result<bool> {
    // Check FileVault status on macOS
    #[cfg(target_os = "macos")]
    {
        use std::process::Command;

        let output = Command::new("fdesetup")
            .arg("status")
            .output()?;

        let status = String::from_utf8_lossy(&output.stdout);
        Ok(status.contains("FileVault is On"))
    }

    #[cfg(not(target_os = "macos"))]
    {
        Ok(false)
    }
}

async fn check_firewall_status() -> Result<bool> {
    // Check firewall status on macOS
    #[cfg(target_os = "macos")]
    {
        use std::process::Command;

        let output = Command::new("sudo")
            .args(&["/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"])
            .output()?;

        let status = String::from_utf8_lossy(&output.stdout);
        Ok(status.contains("enabled"))
    }

    #[cfg(not(target_os = "macos"))]
    {
        Ok(false)
    }
}
