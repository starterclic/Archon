use anyhow::{Context, Result};
use log::{debug, error};
use reqwest::Client;
use serde_json::json;

use crate::collectors::SystemInfo;
use crate::config::Config;

pub struct ApiClient {
    client: Client,
    config: Config,
}

impl ApiClient {
    pub fn new(config: Config) -> Self {
        let client = Client::builder()
            .timeout(std::time::Duration::from_secs(30))
            .build()
            .expect("Failed to create HTTP client");

        ApiClient { client, config }
    }

    pub async fn send_heartbeat(&self, system_info: &SystemInfo) -> Result<()> {
        let url = format!("{}/api/devices/heartbeat", self.config.server_url);

        debug!("Sending heartbeat to {}", url);

        let payload = json!({
            "hostname": system_info.hostname,
            "os_version": system_info.os_version,
            "antivirus_status": system_info.antivirus_status,
            "bitlocker_enabled": system_info.bitlocker_enabled,
            "firewall_enabled": system_info.firewall_enabled,
            "last_update_date": system_info.last_update_date,
            "additional_data": system_info.additional_data
        });

        let response = self
            .client
            .post(&url)
            .header("X-Device-Token", &self.config.device_token)
            .json(&payload)
            .send()
            .await
            .context("Failed to send heartbeat to server")?;

        if !response.status().is_success() {
            let status = response.status();
            let error_text = response.text().await.unwrap_or_default();
            error!("Server returned error: {} - {}", status, error_text);
            return Err(anyhow::anyhow!(
                "Heartbeat failed with status {}: {}",
                status,
                error_text
            ));
        }

        debug!("Heartbeat response: {:?}", response);

        Ok(())
    }

    pub async fn register_device(&self, hostname: &str, os_version: &str, tenant_id: &str) -> Result<String> {
        let url = format!("{}/api/devices/register", self.config.server_url);

        let payload = json!({
            "tenant_id": tenant_id,
            "hostname": hostname,
            "os_version": os_version
        });

        let response = self
            .client
            .post(&url)
            .json(&payload)
            .send()
            .await
            .context("Failed to register device")?;

        if !response.status().is_success() {
            let error_text = response.text().await.unwrap_or_default();
            return Err(anyhow::anyhow!("Registration failed: {}", error_text));
        }

        let device_data: serde_json::Value = response.json().await?;
        let device_token = device_data["device_token"]
            .as_str()
            .context("Missing device_token in response")?
            .to_string();

        Ok(device_token)
    }
}
