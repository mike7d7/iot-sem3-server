# Server
Consiste de dos módulos, un broker MQTT escrito en Rust que recibe los datos de la ESP32 y los escribe en la base de datos de SQLite. Y el dashboard escrito en Python con Streamlit, el cual lee datos de la base de datos y genera las gráficas y vistas correspondientes.

## Compilación y ejecución
### Módulo de Rust
Entrar a la devshell con `nix develop`.

Compilar con `cargo build --release`.

Ejecutar con `./target/release/iot-server` o con `cargo run --release`.

### Módulo de Dashboard
Entrar a la devshell con `nix develop`.

Ejecutar con `streamlit run dashboard/DashBoard.py`

## Base de datos
```mermaid
erDiagram
    CLIENT {
        string id
        float radius
        float max_height
        float tank_height
    }
    DATA_ENTRY {
        string id
        int timestamp
        float distance
        int pressure
    }
    CLIENT ||--|{ DATA_ENTRY : has
```

