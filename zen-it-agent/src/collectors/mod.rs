use anyhow::Result;
use serde::{Deserialize, Serialize};

#[cfg(windows)]
mod windows;

#[cfg(unix)]
mod unix;

#[derive(Debug, Serialize, Deserialize)]
pub struct SystemInfo {
    pub hostname: String,
    pub os_version: String,
    pub antivirus_status: String,
    pub bitlocker_enabled: bool,
    pub firewall_enabled: bool,
    pub last_update_date: Option<String>,
    pub additional_data: serde_json::Value,
}

pub struct SystemCollector;

impl SystemCollector {
    pub fn new() -> Self {
        SystemCollector
    }

    pub async fn collect_all(&self) -> Result<SystemInfo> {
        #[cfg(windows)]
        {
            windows::collect_system_info().await
        }

        #[cfg(unix)]
        {
            unix::collect_system_info().await
        }
    }
}
