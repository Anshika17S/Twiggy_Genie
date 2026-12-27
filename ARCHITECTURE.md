# Twiggy Genie Architecture

## System overview

The browser receives static HTML, CSS, and JavaScript from FastAPI at `/`. It sends authenticated REST requests to the same app. Optional voice input and spoken replies use the browser's Web Speech API. Genie streams chat events from `/api/chat`, calls an OpenAI-compatible LLM, and uses an internal Streamable HTTP MCP client to reach the app's authenticated `/mcp` endpoint. REST and MCP operations share the catalog, cart, order, and safety services.

```mermaid
flowchart LR
    Browser[Browser]
    Web["FastAPI serves frontend HTML CSS JS at /"]
    API[FastAPI REST API and SSE]
    Genie[Genie agent]
    LLM[OpenAI-compatible LLM provider]
    Client[Internal MCP client]
    MCP[Authenticated Streamable HTTP /mcp]
    Tools[Eight MCP tools]
    Services[Catalog cart and order services]
    Safety[Code-enforced safety checks]
    DB[(DATABASE_URL database)]
    Neon[(Neon PostgreSQL deployment)]
    SQLite[(SQLite local development and tests)]

    Browser --> Web
    Browser <-->|Bearer-authenticated HTTP and SSE| API
    API --> Genie
    Genie <-->|Chat completions and tool schemas| LLM
    Genie --> Client
    Client -->|Bearer token| MCP
    MCP --> Tools
    API --> Services
    Tools --> Services
    Services --> Safety
    Services --> DB
    DB -. deployed DATABASE_URL .-> Neon
    DB -. local DATABASE_URL .-> SQLite
```

`DATABASE_URL` selects the database; the application code supports PostgreSQL and SQLite. The project deployment notes identify Neon PostgreSQL, but the actual deployment connection string is configured outside the source tree. Genie sends the authenticated user's bearer token to its internal MCP client. The MCP wrapper validates it and scopes each tool call to that user.

## Data model

The core food-ordering entities are documented in [SCHEMA.md](./SCHEMA.md). The executable SQLAlchemy models in `backend/app/models.py` contain twelve tables: the nine core tables plus `chat_sessions`, `chat_messages`, and `chat_turns` for persisted chat state and usage.

```mermaid
erDiagram
    USERS ||--o{ AUTH_TOKENS : authenticates
    USERS ||--o| CARTS : owns
    USERS ||--o{ ORDER_CONFIRMATIONS : previews
    USERS ||--o{ ORDERS : places
    USERS ||--o| CHAT_SESSIONS : chats
    RESTAURANTS ||--o{ DISHES : offers
    RESTAURANTS o|--o{ CARTS : selected_for
    RESTAURANTS ||--o{ ORDERS : fulfills
    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : selected
    ORDERS ||--|{ ORDER_ITEMS : contains
    DISHES ||--o{ ORDER_ITEMS : ordered
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : stores
    CHAT_SESSIONS ||--o{ CHAT_TURNS : records

    USERS {
        int id PK
        string email "nullable unique"
        string password_hash "nullable"
        string name "nullable"
        string address_text "nullable"
        float lat "nullable"
        float lng "nullable"
        string city "nullable"
        string diet "nullable"
        json allergens
        float default_budget "nullable"
        datetime created_at
    }
    AUTH_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime created_at
        datetime expires_at
    }
    RESTAURANTS {
        string id PK
        string name
        string city
        string cuisine
        string description
        float lat
        float lng
        float rating
        string open_hours
        bool is_open
        int price_band
    }
    DISHES {
        string id PK
        string restaurant_id FK
        string name
        string veg_type
        bool jain_friendly
        int spice_level
        json allergens
        float price
        int prep_minutes
        float rating
    }
    CARTS {
        int id PK
        int user_id FK "unique"
        string restaurant_id FK "nullable"
        datetime updated_at
    }
    CART_ITEMS {
        int id PK
        int cart_id FK
        string dish_id FK
        int quantity
    }
    ORDER_CONFIRMATIONS {
        string id PK
        int user_id FK
        json cart_snapshot
        float total
        datetime created_at
        datetime expires_at
        bool used
    }
    ORDERS {
        int id PK
        int user_id FK
        string restaurant_id FK
        string status
        float total
        int eta_minutes
        datetime created_at
        datetime updated_at
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        string dish_id FK
        string name
        float price
        int quantity
    }
    CHAT_SESSIONS {
        int id PK
        int user_id FK "unique"
        int turn_count
        string pending_confirmation_id "nullable"
        float pending_total "nullable"
        int pending_preview_turn "nullable"
        bool pending_high_value
        bool high_value_confirmed_once
        int high_value_prompt_turn "nullable"
        datetime updated_at
    }
    CHAT_MESSAGES {
        int id PK
        int session_id FK
        int turn_index
        string role
        string content "nullable"
        json tool_calls "nullable"
        string tool_call_id "nullable"
        string name "nullable"
        datetime created_at
    }
    CHAT_TURNS {
        int id PK
        int session_id FK
        int turn_index
        json tool_names
        int tool_calls_count
        int latency_ms
        int prompt_tokens
        int completion_tokens
        int total_tokens
        string model "nullable"
        datetime created_at
    }
```

`users.email` and `users.password_hash` can be null for users created by `/api/eval/token`. Auth tokens are returned to the caller but only their SHA-256 hashes are stored; the configured token lifetime is 30 days. Each user has at most one cart and one chat session. Order confirmations store a cart snapshot, expire after ten minutes, and are single-use.

## Order flow

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant API as FastAPI /api/chat
    participant Genie
    participant LLM as OpenAI-compatible LLM
    participant MCP as Authenticated /mcp
    participant Services as Safety and order services
    participant DB as DATABASE_URL database

    User->>Browser: Describe meal request
    Browser->>API: POST /api/chat with bearer token
    API->>Genie: Profile, cart, message, recent history
    Genie->>LLM: Request with allowed tool schemas
    LLM-->>Genie: Search, cart, or preview tool call
    Genie->>MCP: Tool call with the same bearer token
    MCP->>Services: Authenticated operation
    Services->>DB: Apply safety checks and read/write state
    DB-->>Services: Result
    Services-->>MCP: Structured result
    MCP-->>Genie: Tool result
    Genie-->>Browser: Stream reply, tool trace, cart, or preview
    User->>Browser: Confirm with a clear "yes"
    Browser->>API: POST /api/chat
    API->>Genie: Pending preview and confirmation
    Genie->>MCP: place_order with confirmation id
    MCP->>Services: Revalidate preview, cart, restaurant, and dish safety
    Services->>DB: Atomically consume confirmation and create order
    DB-->>Services: Created order
    Services-->>MCP: Order result
    MCP-->>Genie: Tool result
    Genie-->>Browser: Order reply and status tracking starts
```

The LLM is not given `place_order` in its tool schema. In the Genie chat path, server code places an order only after a clear confirmation for a previously shown preview; an order over ₹2,000 requires a second clear “yes” in Genie. Direct REST and MCP order calls do not infer confirmation from natural language; they require a valid confirmation id. The order service rechecks the confirmation owner, expiry and use, the current cart snapshot and prices, restaurant openness, and dish safety before writing the order and clearing the cart.

The status lifecycle is `PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`; cancellation sets `CANCELLED` while an order is still cancellable. Status is computed from elapsed time and `SIM_SPEED` when an order is read. The SSE endpoint polls for changes and opens a short-lived database session for each poll; there is no background delivery worker.

## Trade-offs and known limits

- **One service:** The web UI, REST API, Genie, and MCP endpoint share one FastAPI application. This keeps deployment and authentication paths small, but they share a process and scaling boundary.
- **Seeded catalog:** `backend/seed.py` loads restaurant and dish data from JSON files. No restaurant-provider, inventory, payment processor, or courier integration is present in the inspected application.
- **Simulator instead of worker:** Order progress is a time-based simulation; it is not a restaurant or courier status feed. `SIM_SPEED` controls the progression rate.
- **Code guardrails:** Diet/allergen checks are implemented in `safety.py` and the cart/order services. Restaurant and dish text is treated as untrusted. Genie cannot place an order directly; the server checks confirmation state and high-value confirmation.
- **Plain web UI:** The browser app is static HTML, CSS, and JavaScript served by FastAPI, with no frontend build step. This reduces setup work but keeps UI behavior in a small hand-written client.
- **External quotas:** Database hosting and the LLM provider are configured outside the repository. Provider or hosting quotas and free-tier limits can affect availability; their current plan, cost, and quota are not represented in code.
- **Schema evolution:** Startup creates tables with SQLAlchemy `create_all`; no versioned migration tool is configured in the backend requirements.
- **CORS configuration:** `CORS_ORIGINS` defaults to `*` in code when unset. Set it explicitly to the intended browser origins in a deployment.
- **Evaluation:** 25 of 40 sample intents were run and 18 passed (72%). The failures and limits are listed in [README.md](./README.md#evaluation).
