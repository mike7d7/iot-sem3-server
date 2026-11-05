```mermaid
erDiagram
    CLIENT {
        string id
        float radius
        float max_height
    }
    DATA_ENTRY {
        string id
        int timestamp
        float distance
        int pressure
    }
    CLIENT ||--|{ DATA_ENTRY : has
```
