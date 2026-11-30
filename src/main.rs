use mqtt5::broker::{
    BrokerConfig, BrokerEventHandler, ClientPublishEvent, MqttBroker, PublishAction,
};
use rusqlite::Connection;
use serde::Deserialize;
use std::{
    future::Future,
    net::SocketAddr,
    pin::Pin,
    sync::{Arc, Mutex},
};

use crate::db::{Client, DataEntry, create_tables, insert_into_clients, insert_into_data_entries};

struct PrintValues {
    db_conn: Arc<Mutex<Connection>>,
}

mod db;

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

            let data_entry = DataEntry::new(
                client.to_string(),
                payload.timestamp,
                payload.distance_cm,
                payload.pressure,
            );
            match insert_into_data_entries(self.db_conn.clone(), data_entry) {
                Ok(_) => (),
                Err(err) => eprintln!("Error inserting data entry: {}", err),
            }
            // Continue normal MQTT routing to subscribers.
            PublishAction::Continue
        })
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let db_path = "dashboard/iot.db";

    // TODO: change unwrap() for something to handle the error case
    let db_conn = Connection::open(db_path).unwrap();
    // let db_conn = match Connection::open(db_path) {
    //     Ok(val) => val,
    //     Err(e) => {
    //         eprintln!("Error connecting to db: {}", e);
    //         None
    //     }
    // };

    match create_tables(&db_conn) {
        Ok(_) => (),
        Err(err) => eprintln!("Error creating tables: {}", err),
    };

    // TODO: have a better way to add clients
    // let client1 = Client::new("client-1".to_string(), 0.42, 1.08, 7.5);
    // match insert_into_clients(&db_conn, client1) {
    //     Ok(_) => (),
    //     Err(err) => eprintln!("Error inserting client: {}", err),
    // }

    let handler = PrintValues {
        db_conn: Arc::new(Mutex::new(db_conn)),
    };
    let config = BrokerConfig::default()
        .with_bind_address("0.0.0.0:1883".parse::<SocketAddr>()?)
        .with_event_handler(Arc::new(handler));

    let mut broker = MqttBroker::with_config(config).await?;

    println!("MQTT broker listening on 127.0.0.1:1883");
    broker.run().await?;

    Ok(())
}
