use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Config {
    pub server_url: String,
    pub device_token: String,
    pub heartbeat_interval: u64,
}

impl Config {
    pub fn load() -> Result<Self> {
        let config_path = Self::get_config_path()?;

        if !config_path.exists() {
            return Err(anyhow::anyhow!(
                "Configuration file not found at {:?}. Please run the installer first.",
                config_path
            ));
        }

        let config_content = fs::read_to_string(&config_path)
            .context("Failed to read configuration file")?;

        let config: Config = serde_json::from_str(&config_content)
            .context("Failed to parse configuration file")?;

        Ok(config)
    }

    pub fn save(&self, path: &PathBuf) -> Result<()> {
        let config_content = serde_json::to_string_pretty(self)?;
        fs::write(path, config_content).context("Failed to write configuration file")?;
        Ok(())
    }

    fn get_config_path() -> Result<PathBuf> {
        #[cfg(windows)]
        {
            let config_dir = PathBuf::from("C:\\ProgramData\\ZenIT");
            std::fs::create_dir_all(&config_dir)?;
            Ok(config_dir.join("config.json"))
        }

        #[cfg(unix)]
        {
            let config_dir = PathBuf::from("/etc/zen-it");
            std::fs::create_dir_all(&config_dir)?;
            Ok(config_dir.join("config.json"))
        }
    }

    pub fn default() -> Self {
        Config {
            server_url: "http://localhost:8054".to_string(),
            device_token: String::new(),
            heartbeat_interval: 300, // 5 minutes
        }
    }
}
