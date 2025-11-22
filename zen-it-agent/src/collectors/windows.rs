use anyhow::{Context, Result};
use serde_json::json;
use std::process::Command;

use super::SystemInfo;

pub async fn collect_system_info() -> Result<SystemInfo> {
    Ok(SystemInfo {
        hostname: get_hostname()?,
        os_version: get_os_version()?,
        antivirus_status: check_antivirus_status().await?,
        bitlocker_enabled: check_bitlocker_status().await?,
        firewall_enabled: check_firewall_status().await?,
        last_update_date: get_last_update_date().await?,
        additional_data: json!({}),
    })
}

fn get_hostname() -> Result<String> {
    let output = Command::new("hostname")
        .output()
        .context("Failed to execute hostname command")?;

    Ok(String::from_utf8_lossy(&output.stdout).trim().to_string())
}

fn get_os_version() -> Result<String> {
    let output = Command::new("cmd")
        .args(&["/C", "ver"])
        .output()
        .context("Failed to get OS version")?;

    let version = String::from_utf8_lossy(&output.stdout);
    Ok(version.trim().to_string())
}

async fn check_antivirus_status() -> Result<String> {
    // Use PowerShell to check Windows Defender status
    let output = Command::new("powershell")
        .args(&[
            "-NoProfile",
            "-Command",
            "Get-MpComputerStatus | Select-Object -ExpandProperty AntivirusEnabled"
        ])
        .output()
        .context("Failed to check antivirus status")?;

    let status_str = String::from_utf8_lossy(&output.stdout);

    if status_str.trim() == "True" {
        Ok("Active".to_string())
    } else {
        Ok("Inactive".to_string())
    }
}

async fn check_bitlocker_status() -> Result<bool> {
    // Check if C: drive is encrypted with BitLocker
    let output = Command::new("powershell")
        .args(&[
            "-NoProfile",
            "-Command",
            "Get-BitLockerVolume -MountPoint 'C:' | Select-Object -ExpandProperty ProtectionStatus"
        ])
        .output()
        .context("Failed to check BitLocker status")?;

    let status = String::from_utf8_lossy(&output.stdout);
    Ok(status.trim() == "On")
}

async fn check_firewall_status() -> Result<bool> {
    // Check Windows Firewall status
    let output = Command::new("powershell")
        .args(&[
            "-NoProfile",
            "-Command",
            "Get-NetFirewallProfile -Profile Domain,Public,Private | Where-Object {$_.Enabled -eq $false} | Measure-Object | Select-Object -ExpandProperty Count"
        ])
        .output()
        .context("Failed to check firewall status")?;

    let disabled_count = String::from_utf8_lossy(&output.stdout)
        .trim()
        .parse::<i32>()
        .unwrap_or(999);

    // If any profile is disabled, firewall is not fully enabled
    Ok(disabled_count == 0)
}

async fn get_last_update_date() -> Result<Option<String>> {
    // Get the last Windows Update install date
    let output = Command::new("powershell")
        .args(&[
            "-NoProfile",
            "-Command",
            "(Get-HotFix | Sort-Object -Property InstalledOn -Descending | Select-Object -First 1).InstalledOn.ToString('yyyy-MM-dd')"
        ])
        .output()
        .context("Failed to get last update date")?;

    let date_str = String::from_utf8_lossy(&output.stdout).trim().to_string();

    if date_str.is_empty() {
        Ok(None)
    } else {
        Ok(Some(date_str))
    }
}
