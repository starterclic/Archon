use anyhow::Result;
use log::{error, info};
use std::time::Duration;
use tokio::time;

mod collectors;
mod communication;
mod config;

use collectors::SystemCollector;
use communication::ApiClient;
use config::Config;

#[tokio::main]
async fn main() -> Result<()> {
    // Initialize logging
    env_logger::init();

    info!("🚀 Zen-IT Agent starting...");

    // Load configuration
    let config = Config::load()?;
    info!("✅ Configuration loaded");

    // Initialize API client
    let api_client = ApiClient::new(config.clone());

    // Initialize system collector
    let collector = SystemCollector::new();

    info!("✅ Agent initialized successfully");
    info!("Agent will send heartbeat every {} seconds", config.heartbeat_interval);

    // Main loop
    loop {
        match run_heartbeat(&collector, &api_client).await {
            Ok(_) => info!("✅ Heartbeat sent successfully"),
            Err(e) => error!("❌ Heartbeat failed: {}", e),
        }

        // Wait for next heartbeat interval
        time::sleep(Duration::from_secs(config.heartbeat_interval)).await;
    }
}

async fn run_heartbeat(collector: &SystemCollector, api_client: &ApiClient) -> Result<()> {
    // Collect system information
    let system_info = collector.collect_all().await?;

    info!(
        "Collected system info: hostname={}, os={}",
        system_info.hostname, system_info.os_version
    );

    // Send to server
    api_client.send_heartbeat(&system_info).await?;

    Ok(())
}
