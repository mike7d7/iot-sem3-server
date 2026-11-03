use mqtt5::broker::{
    BrokerConfig, BrokerEventHandler, ClientPublishEvent, MqttBroker, PublishAction,
};
use serde::Deserialize;
use std::{future::Future, net::SocketAddr, pin::Pin, sync::Arc};

struct PrintValues;

#[derive(Debug, Deserialize)]
struct SensorReading {
    timestamp: u32,
    distance_cm: f32,
    pressure: u16,
}

impl BrokerEventHandler for PrintValues {
    fn on_client_publish<'a>(
        &'a self,
        event: ClientPublishEvent,
    ) -> Pin<Box<dyn Future<Output = PublishAction> + Send + 'a>> {
        Box::pin(async move {
            let client = event.client_id.clone();
            let topic = event.topic.clone();
            let payload: SensorReading = rmp_serde::from_slice(&event.payload).unwrap();
            println!(
                "client={} topic={} timestamp={} distance={}cm pressure={}",
                client, topic, payload.timestamp, payload.distance_cm, payload.pressure
            );

            // Continue normal MQTT routing to subscribers.
            PublishAction::Continue
        })
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let config = BrokerConfig::default()
        .with_bind_address("0.0.0.0:1883".parse::<SocketAddr>()?)
        .with_event_handler(Arc::new(PrintValues));

    let mut broker = MqttBroker::with_config(config).await?;

    println!("MQTT broker listening on 127.0.0.1:1883");
    broker.run().await?;

    Ok(())
}
