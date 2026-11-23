use std::sync::{Arc, Mutex};

use rusqlite::{Connection, Error};

#[derive(Debug)]
pub struct Client {
    id: String,
    radius: f32,
    max_height: f32,
    tank_height: f32,
}

#[derive(Debug)]
pub struct DataEntry {
    client_id: String,
    timestamp: u32,
    distance: f32,
    pressure: u16,
}

impl Client {
    pub fn new(id: String, radius: f32, max_height: f32, tank_height: f32) -> Client {
        Client {
            id,
            radius,
            max_height,
            tank_height,
        }
    }
}

impl DataEntry {
    pub fn new(client_id: String, timestamp: u32, distance: f32, pressure: u16) -> DataEntry {
        DataEntry {
            client_id,
            timestamp,
            distance,
            pressure,
        }
    }
}

pub fn create_tables(conn: &Connection) -> Result<(), Error> {
    match conn.execute("PRAGMA foreign_keys = ON;", ()) {
        Ok(_) => {}
        Err(err) => return Err(err.into()),
    }
    match conn.execute(
        "CREATE TABLE IF NOT EXISTS client(
            id TEXT PRIMARY KEY,
            radius REAL,
            max_height REAL,
            tank_height REAL
        )",
        (),
    ) {
        Ok(_) => (),
        Err(err) => return Err(err.into()),
    }

    match conn.execute(
        "CREATE TABLE IF NOT EXISTS data_entries (
            client_id TEXT,
            timestamp INTEGER,
            distance REAL,
            pressure INT,
            PRIMARY KEY (client_id, timestamp)
            FOREIGN KEY (client_id) REFERENCES client(id)
        )",
        (),
    ) {
        Ok(_) => {
            println!("Created table data_entries");
        }
        Err(err) => return Err(err.into()),
    }

    Ok(())
}

pub fn insert_into_clients(conn: &Connection, data: Client) -> Result<(), Error> {
    match conn.execute(
        "INSERT INTO client (id, radius, max_height, tank_height) values (?1, ?2, ?3, ?4)",
        (&data.id, &data.radius, &data.max_height, &data.tank_height),
    ) {
        Ok(_) => (),
        Err(err) => return Err(err.into()),
    }

    Ok(())
}

pub fn insert_into_data_entries(
    conn: Arc<Mutex<Connection>>,
    data: DataEntry,
) -> Result<(), Error> {
    match conn.lock().unwrap().execute(
        "INSERT INTO data_entries (client_id, timestamp, distance, pressure) values (?1, ?2, ?3, ?4)",
        (&data.client_id, &data.timestamp, &data.distance, &data.pressure),
    ) {
        Ok(_) => (),
        Err(err) => return Err(err.into()),
    }

    Ok(())
}
