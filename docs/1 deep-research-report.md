# Executive Summary

A **smart irrigation system** integrates IoT sensors, predictive forecasting, and an LLM-based decision agent using an MCP (Model-Control Protocol) tool architecture. The goal is to **optimize irrigation** by using real-time and predicted data (soil moisture, weather, etc.) to water only when needed, conserving water and improving crop health. The system ingests sensor data via a gateway, stores it in a time-series database, runs ML models to forecast soil moisture/rain, and feeds all context into an LLM agent that reasons and issues irrigation commands. Security (TLS, auth, signed firmware), robust testing, and evaluation metrics (water saved, decision accuracy, FPR/FNR, latency, energy use) are key. A high-level **technical architecture** is shown below.

```mermaid
flowchart LR
  subgraph Field Devices
    S1[Soil Moisture Sensor]
    S2[Rain Sensor]
    S3[Temp/Humidity Sensor]
    S4[Water Flow Sensor]
    S1 -- analog --> MCU[Microcontroller (ESP32)]
    S2 -- digital --> MCU
    S3 -- digital --> MCU
    S4 -- digital --> MCU
    MCU -- Wi-Fi/LTE/MQTT --> Gateway[Raspberry Pi / Edge Node]
    Pump[Water Pump & Valve] -- Relay --> MCU
  end
  subgraph Cloud/Backend
    Gateway --> Broker[(MQTT Broker / API Gateway)]
    DataStore[(Time-Series DB)] 
    ForecastSvc[Forecast ML Services]
    HistorySvc[History DB/API]
    LLM_Agent[LLM Decision Agent]
    ActuatorCtrl[Actuator Control API]
    UI[Human Dashboard]
    Broker --> DataStore
    Broker --> ForecastSvc
    Broker --> HistorySvc
    DataStore --> ForecastSvc
    ForecastSvc --> MCP_Forecast
    HistorySvc --> MCP_History
    UI --> MCP_Human
    LLM_Agent --uses--> MCP_SoilMoisture
    LLM_Agent --uses--> MCP_Forecast
    LLM_Agent --uses--> MCP_History
    LLM_Agent --uses--> MCP_Human
    LLM_Agent --calls--> ActuatorCtrl
  end
```

In practice, sensors (soil moisture, rain, temperature/humidity, flow) feed data to an ESP32 or similar, which publishes via **MQTT**/HTTP to the backend. A database (e.g. InfluxDB/TimescaleDB) records all readings. Forecasting microservices (e.g. LSTM, XGBoost models) predict future soil moisture, rain probability, and temperature. An **LLM agent** (e.g. LLaMA-3, Mistral, or Qwen) receives the current and predicted context via an MCP interface. It invokes tools (e.g. `get_soil_moisture()`, `predict_rain()`) and reasons (via few-shot prompts or fine-tuning) to decide on irrigation. Its decisions (water ON/OFF) are sent to actuators through a secure control API. The LLM is sandboxed (observability-driven) to block unsafe actions. All software components run either at the edge (for latency) or in the cloud (for compute), as detailed below. 

Key metrics: **water saved** (vs. baseline), **decision accuracy** (match to expert/farmer), classification metrics (TP/FP rates), **latency** of decisions, **energy** consumption. Tables compare candidate ML and LLM models. The implementation checklist at the end summarizes tasks.

# Goals and Scope

- **Goals:** Minimize water use while ensuring crops are adequately irrigated. Provide an intelligent irrigation agent that combines sensor data, weather forecasts, and expert knowledge. Enable real-time (and anticipatory) irrigation decisions, potentially via a natural-language interface for farmers.
- **In-Scope:** 
  - Soil moisture measurement and rain detection via IoT sensors.
  - Predictive models for soil moisture, rain probability, and temperature.
  - LLM-based agent (e.g. LLaMA/Mistral) that uses sensor + forecast data.
  - MCP-style tool API integration (LLM calls sensor/forecast/history tools).
  - Actuation of water pumps/valves.
  - Data storage (time-series DB), API backend, dashboard interface.
- **Out-of-Scope:** Complex plant health monitoring (beyond moisture/temperature), external weather APIs (we use local predictions), multi-language UI (English assumed), advanced robotics.

## Stakeholders

- **Farmers/User:** Need water-saving automated irrigation.
- **Researchers/Developers:** Implement AI and IoT system for thesis.
- **Agronomists:** Provide domain knowledge (e.g. watering guidelines).
- **System Administrators:** Maintain the backend infrastructure.

## Constraints

- **Hardware:** Limited budget (low-cost sensors, microcontrollers). Possibly intermittent connectivity in fields.
- **Data:** Small-scale test dataset (pilot farm) initially; model performance limited by available data.
- **LLM:** Must run on available hardware (e.g. on-prem GPU or CPU); open-license model preferred (Apache/MIT).
- **Regulatory:** Compliance with local IoT regulations (encryption, update support).
- **Time:** Graduation project (~6–12 months).

## Assumptions

- **Sampling Interval:** Assume sensors sample every 5–10 minutes (configurable).
- **Data Volume:** Assume up to 10 sensors × (12 samples/hour) × (24 hours) × (365 days) ≈ 105,000 records/year. 
- **Connectivity:** Assume Wi-Fi/Cellular connectivity to cloud during irrigation times.
- **Power:** Reliable 12V supply for valves and microcontroller; backup battery not explicitly planned.
- **Environment:** Typical crop field (e.g. vegetable farm) under tropical/subtropical climate.

*(Unspecified items like exact sampling rates, crop type, and dataset size are marked as assumptions above.)*

## Success Criteria

- **Water Efficiency:** ≥30% reduction in water usage vs. naive schedule (target based on literature [26]).
- **Decision Accuracy:** LLM agent decisions match an expert baseline at ≥90% (few FP/FN as in [26]).
- **System Reliability:** ≥99% uptime of sensors and network.
- **Latency:** End-to-end decision latency <1s (for local LLM inference) or <5s (cloud LLM).
- **Scalability:** Support at least 3 irrigation zones; modularly extendable.

# Features (Prioritized)

1. **Real-Time Monitoring:** Collect and display soil moisture, rainfall, temperature data.
2. **ML Forecasting:** Train models to forecast rain and soil moisture. Provide API for predictions.
3. **LLM Decision Agent:** Integrate an LLM (tool-calling style) to decide “water or not” using sensor+forecast context.
4. **Actuator Control:** Automate valve/pump control based on LLM decisions; allow manual override.
5. **Data Logging:** Store sensor and action history in time-series DB with retention policy.
6. **Safety & Security:** TLS encryption, authenticated APIs, signed OTA firmware, sandboxing (observability-driven) for LLM .
7. **User Interface:** Simple dashboard or app to view status, logs, and override controls.
8. **Testing/Metrics:** Tools to evaluate irrigation (water volume, decision errors) and run A/B field experiments.

# System Architecture

The system comprises field devices, a gateway, backend services, and the LLM agent. Key components:

- **Sensors & Microcontroller:** Soil moisture (capacitive), rain (tipping bucket or resistive), DHT22/11 (temp/humidity), optional flow meter. These connect to an MCU (e.g. ESP32) that reads values.
- **Gateway:** A Raspberry Pi or local PC running MQTT broker and edge services. Collects sensor data (via MQTT or HTTP) and forwards to cloud or database.
- **Time-Series Database:** (InfluxDB or TimescaleDB) stores timestamped sensor readings and actuator logs.
- **Forecasting Service:** Microservices (REST API) running ML models (e.g. XGBoost/LSTM) that predict rain probability, soil moisture, and temperature for future time steps.
- **MCP Tool API Layer:** Lightweight REST endpoints (or gRPC) for each tool (sensors, forecasts, history, human input). The LLM agent calls these tools instead of raw DB.
- **LLM Agent:** A dialogic agent (e.g. LLaMA 3 or Mistral 7B) with a prompt template that uses retrieved data. It selects which tool to call and reasons on outputs to make irrigation decisions.
- **Actuator API:** Secured API to turn pumps/valves ON or OFF. Enforces policies (e.g. no watering during heavy rain).
- **Dashboard:** (Optional) Web/mobile UI for users to observe sensors, forecasts, and override commands.

**Data Flow:** Sensors → Gateway (MQTT/HTTP) → Database & Forecast Model inputs → Forecast outputs + current readings → MCP APIs → LLM agent → Decision → Actuator command → Pump.

```mermaid
sequenceDiagram
    participant MCU as Sensor MCU
    participant GW as Gateway
    participant DB as Time-Series DB
    participant FC as Forecast ML Service
    participant LLM as LLM Agent
    participant ACT as Actuator API
    MCU->>GW: publish soilMoisture, temperature, etc.
    GW->>DB: write sensor data (HTTP API)
    GW->>FC: request rainForecast, moistureForecast
    FC-->>GW: returns probability P(rain), next-moisture
    GW->>LLM: send context (sensors+forecast) via MCP calls
    LLM->>GW: get_soil_moisture(zone), predict_rain(), ...
    LLM-->>GW: decision (e.g. "DO NOT WATER")
    GW->>ACT: API call (pump=OFF)
```

# Component Responsibilities

- **Sensor MCU (ESP32):** Reads analog/digital sensor values, debounces noise, and sends data periodically (via MQTT or HTTP). Supports OTA updates for firmware.
- **Gateway (Edge Node):** 
  - Runs **MQTT broker** for local message routing. 
  - Forwards/archives sensor data to DB via REST or direct DB client.
  - Hosts MCP server endpoints for LLM to call (acts as “Tool Server”).
  - May host forecasting models (or send requests to cloud ML service).
  - Implements actuator control logic (executes LLM command after safety checks).
- **Database (InfluxDB/TimescaleDB):** Stores raw sensor readings (schema: timestamp, sensor_id, zone, value), and control logs. Applies retention (e.g. keep raw data 1 year; downsample monthly aggregates after 1 month).
- **Forecast Services:** 
  - **RainForecast API:** Input weather features (past rainfall, humidity, pressure), output rainfall probability (%).
  - **SoilMoistureForecast API:** Predict moisture level after N minutes.
  - **TemperatureForecast API:** (optional) predict temperature.
  Each exposes endpoints (e.g. `/predict_rain?minAhead=30`).
- **MCP Tool APIs:** Defined REST endpoints with JSON interfaces. For example:
  
  | Tool                    | Endpoint             | Method | Params                | Returns                            | Auth      |
  |-------------------------|----------------------|--------|-----------------------|------------------------------------|-----------|
  | Get Soil Moisture       | `GET /api/soil`      | GET    | `zone` (int)          | `{moisture: float, time: ISO}`      | Bearer JWT|
  | Get Forecast (Rain)     | `GET /api/predict/rain` | GET | `minutes` (int)      | `{rainProb: 0-100}`                | Bearer JWT|
  | Get Forecast (Moisture)| `GET /api/predict/moisture` | GET | `minutes`         | `{moisture: float}`                | Bearer JWT|
  | Get History (Irrigation)| `GET /api/history/irrigation` | GET | `start, end`    | `[{zone,time,action}]`             | Bearer JWT|
  | Get Human Observation   | `GET /api/field_observation` | GET | -               | `{notes: string}` or null         | Bearer JWT|
  | Actuator Control        | `POST /api/irrigate` | POST   | `zone, action`        | `{status: success}`               | Bearer JWT|

  *Authentication* is via JWT or API token to ensure only authorized agents/clients control pumps.

- **LLM Agent:** 
  - Maintains a system/prompt template that describes the goal (“prevent watering before rain”), facts (soil moist, forecast), and available tools.
  - Uses few-shot examples to improve tool-usage or fine-tunes on any farm-specific data.
  - Performs *tool-calling reasoning*: decides which tools to invoke (via MCP) in sequence, processes results, and outputs decision text or action code.
  - Must operate in a sandbox so its tool calls are monitored and enforced by policy.
- **Actuator Controller:** Receives LLM’s instruction (e.g. “WATER ZONE 1” or “NO WATER”) and energizes solenoid valves accordingly. Checks safety (e.g. if rain detected, override and cancel command).

# Data Pipeline

1. **Ingestion:** Sensors publish to Gateway (MQTT). The Gateway buffers or forwards to DB at fixed intervals (or as data arrives).
2. **Storage Schema:** Use a time-series DB. Each measurement has fields: `timestamp`, `sensor_id`/`zone`, `type` (moisture/temp/etc), `value`. Use tags for zone/plant type. Actuation logs similarly stored.
3. **Retention & Aggregation:** Raw data retention = 1–2 years. Apply *downsampling*: after 1 month, aggregate to hourly/daily to reduce volume. For example, InfluxDB “bucket” retention drops old data automatically.
4. **Forecast Data:** Predicted values also logged (with forecast horizon).
5. **Access:** Both real-time queries (for dashboards) and batch queries (for training models, e.g., past year's data).

Citations: In time-series DBs like InfluxDB, a *bucket retention period* defines how long data is kept. For example, set bucket retention = 1 year.

# Forecasting Models

We consider one model per target:

- **Soil Moisture Forecasting:** Time-series regression. Candidate models: 
  - **LSTM/GRU RNN:** good at sequence patterns. 
  - **XGBoost/Random Forest:** on lagged features (weather, past moisture). 
  - **Temporal Fusion Transformer (TFT):** for multi-horizon.
- **Rain Probability Forecast:** Classification/regression on weather features. Candidates:
  - **XGBoost/LightGBM:** handle tabular features (humidity, pressure, clouds). 
  - **Logistic Regression:** simple baseline.
  - **Neural Network (MLP):** with engineered features.
- **Temperature Forecast:** (optional) Similar to rain: use ARIMA or ML regression.
  
**Evaluation Metrics:** Use MAE/RMSE for continuous forecasts (moisture, temp). For rain (binary), use ROC-AUC, accuracy, F1. Also assess *decision impact*: e.g. false positive irrigation = wasted water, false negative = missed watering.

| Target             | Model Candidates                       | Rationale                                | Metrics                   |
|--------------------|----------------------------------------|------------------------------------------|---------------------------|
| Soil Moisture      | LSTM, XGBoost, Random Forest, TFT      | Capture temporal patterns or non-linear relations | RMSE, MAE, R²            |
| Rain Probability   | XGBoost, Random Forest, Logistic, NN   | Work on weather feature classification   | Accuracy, F1, ROC-AUC     |
| Temperature        | ARIMA, LSTM, XGBoost                  | Seasonal patterns, daily variation       | RMSE, MAE                 |

*Rationale:* LSTM and TFT excel at time-series data, as seen in irrigation studies. Tree ensembles (XGBoost) often provide strong baselines. Evaluation will include comparing predictions to ground truth on a hold-out set, and end-to-end impact on irrigation decisions (via water used).

# LLM Agent and Tools

- **Role:** The LLM (e.g. Llama-3, Mistral, Qwen) acts as a decision-making agent. It *queries tools* (sensor/forecast APIs) to gather context, then reasons in natural language or code to decide irrigation. Prompts include goals, current state, and expected actions. Example prompt fragment:
  > “**Objective:** Ensure efficient irrigation. **Sensors:** Soil moisture=22%, Forecast: 80% rain in 30m. **Question:** Should we water now? Available tools: `get_soil_moisture()`, `predict_rain()`, `record_decision()`. Answer with action code.”
- **Tool-Calling:** Implement via frameworks like LangChain or a custom MCP protocol. The LLM is not given raw DB; it must use provided APIs. This reduces hallucination risk.
- **Fine-tuning/Prompts:** Optionally fine-tune on irrigation dialogues or incorporate retrieval of crop guidelines (like RAG). But focus is on tool use.
- **Safety/Sandbox:** Use *observability-driven sandboxing*: intercept the LLM’s tool invocation, check against a policy (e.g. disallow any network calls outside approved host, disallow disable OTA, etc). All actions are logged for audit.
- **Latency/Hardware:** Smaller models (7–13B) quantized to INT4 (~4–8GB RAM) can run on an edge GPU/CPU (e.g. local Linux box). Larger models require cloud GPUs but incur latency. A hybrid: local decisions (fast) or cloud if rich context is needed. For prototyping, start with an 8B model (e.g. Llama3-8B, Mistral-7B) which can run on a 16GB GPU or even CPU (with <16GB RAM).
- **Open-Weight Models:** Favor Apache/MIT-licensed models. Candidates include **Qwen3 (4B/14B)**, **Mistral Small 3.1 (7B)**, **Phi-4-Mini (3.8B)**, **Llama 3 (8B)** (community license). Commercial restrictions (e.g. Llama’s 700M user clause) are unlikely an issue for a thesis.
- **Example Candidates:** 
  - *Llama 3 (8B, community license)* – strong general reasoning, 8K token.
  - *Mistral Small (7B, Apache2)* – strong open-license, 16K token.
  - *Qwen3 (14B, Apache2)* – bilingual model, 8K token.
  - *Phi-4-Mini (3.8B, MIT)* – for very low-resource (small tasks).

(Citations: For license/licensing, see Hugging Face guide. For memory, see LLaMA quantization and practical benchmarks.)

# Deployment Strategy

| Option         | Pros                                        | Cons                                  |
|----------------|---------------------------------------------|---------------------------------------|
| **Edge-only**  | Low latency, offline capability, data privacy | Limited compute (small LLM, slower), maintenance of devices |
| **Cloud**      | Scalable compute (big LLMs), easier updates | Network dependency, recurring costs, data sovereignty |
| **Hybrid**     | Critical low-latency on-edge; heavy tasks in cloud | Complexity of syncing; managing two environments |

*Recommendation:* A hybrid approach. Run critical sensor ingestion, simple rules, and possibly a quantized LLM on an edge node (for instant local decisions). Use cloud (GPU instance) for heavy forecasting model training and fallback LLM queries if needed. All communication via secure channels. See Fig. below.

```mermaid
gantt
    title Project Implementation Timeline
    dateFormat  YYYY-MM-DD
    section Setup & Design
    Literature_Review        :done, a1, 2026-09-01, 15d
    Requirements_Spec        :done, a2, after a1, 14d
    Architecture_Design      :done, a3, after a2, 14d
    section Development
    Procure_Hardware         :done, a4, 2026-10-15, 14d
    IoT_Sensor_Deployment    :active, a5, after a4, 20d
    Data_Pipeline_Dev        :a6, after a5, 30d
    Forecast_Model_Dev       :a7, after a6, 30d
    LLM_Integration          :a8, after a7, 30d
    section Testing
    Unit_Integration_Tests   :a9, after a8, 15d
    Field_Trial_Setup        :a10, after a9, 14d
    A/B_Testing              :a11, after a10, 30d
    section Wrap-up
    Analysis_and_Thesis_Writing :a12, after a11, 30d
```

# Hardware & Communication

- **Sensors:** 
  - *Soil Moisture:* Capacitive moisture sensor (e.g. 2.5–3.3V analog output, <$10). 
  - *Rain:* Tipping-bucket or rain-detection module. 
  - *Temp/Humidity:* DHT22 or BME280 (<$10). 
  - *Optional Flow:* YF-S201 flow meter for pump output.
- **Microcontroller/Gateway:** 
  - *ESP32* (Wi-Fi+BT, 4MB Flash, ~$5–10) to read sensors and control valves.
  - *Raspberry Pi 4* (4–8GB RAM, ~$50) as local hub or edge server.
- **Actuators:** 
  - *Solenoid valves* (12V) for irrigation zones, via *relay modules*.
  - *Water pump* (depending on irrigation system).
- **Network:** 
  - **Protocols:** Use **MQTT** (TCP, lightweight pub/sub) between devices and gateway. MQTT minimizes overhead and supports bi-directional messages for sensor and command data.
  - For some telemetry or actuation, HTTP(S) or CoAP could be used. CoAP (UDP) is an option for very low-power edge sensors, but MQTT is simpler with existing libraries.
  - **Security:** All traffic must use TLS/SSL. Use X.509 certificates per device and mutual TLS if possible. Default passwords disabled. 
  - **Remote Update:** OTA firmware updates via a signed package (to ensure integrity). Possibly use HTTPS or MQTT retained update topic. 
- **Compute/Storage:** 
  - At least one cloud VM with 8–16GB RAM for ML training and LLM inference (or a local GPU/CPU server). 
  - Storage: ~50–100 GB for logs, models, backups. 
- **Open-Source Tools:** Use free tools where possible (e.g. Eclipse Mosquitto for MQTT, FastAPI or Flask for APIs, InfluxDB OSS or TimescaleDB CE, PyTorch/TensorFlow for models).

# Communication Protocols

- **MQTT (recommended):** Efficient for many small IoT messages. Supports QoS, retained messages, last-will. Benchmark: “MQTT dramatically outperforms HTTP when sending multiple messages per connection”. Data (sensor readings) are published on topics (e.g. `farm/zone1/moisture`).
- **HTTP/REST:** Use for non-real-time or one-off calls (e.g. config updates, or MCP tool APIs). 
- **CoAP (optional):** If ultra-low-power sensors are used, CoAP (UDP-based) can save overhead, but it complicates connectivity (usually with IPv6 or a proxy).
- All communication must use **TLS 1.3** or above and strong authentication tokens to prevent eavesdropping or spoofing.

# Security & Safety

- **Network Security:**  
  - Use TLS for MQTT and HTTP endpoints.  
  - Unique device credentials (no shared defaults).  
  - Mutual authentication (certificates/P12 or MQTT username+password).  
- **Authentication:** Bearer tokens (JWT) for all REST APIs. PKI with EST (RFC7030) if scaling to many devices.
- **Firmware:** Sign firmware binaries with a private key and verify on the MCU bootloader (secure boot) to prevent malicious updates.
- **Sandboxing LLM:** Implement *observability-driven sandbox* to intercept LLM tool calls and enforce policy (e.g. only allow approved endpoints, no filesystem writes).
- **Physical Security:** Encase electronics; water-proof sensors; ensure power supply safety (e.g. residual-current device).
- **OTA Updates:** Secure channel (HTTPS/MQTT), verify signature, rollback on failure.
- **Edge Device Hardening:** Disable unnecessary ports, update OS, use firewall rules.

# Testing Plan

- **Unit Tests:** For each microservice/API (forecast model, DB interface, MCP endpoints) using synthetic data.  
- **Integration Tests:** Simulate end-to-end flow (sensor → DB → forecast → LLM → actuator) in a controlled lab.  
- **Hardware-in-the-Loop:** Test real sensors with known moisture levels (e.g. wet/dry soil) to validate readings and thresholds.  
- **A/B Field Trials:** Deploy on two plots: (A) rule-based irrigation, (B) AI-agent irrigation. Measure water usage, soil moisture, plant health. Compare metrics.  
- **Agent Safety Tests:** Attempt to “make” the LLM agent misbehave (e.g. malicious prompt injection) to test sandbox.  
- **Stress Tests:** Inject network delays, sensor dropouts to test system robustness.  
- **User Acceptance:** Have agronomists or farmers review LLM advice for plausibility.

# Evaluation Metrics

- **Water Saved:** Volume reduction (liters) vs baseline schedule. Also *Water Use Efficiency* (yield per liter).  
- **Decision Accuracy:** % of LLM decisions matching a human expert (treated as ground truth).  
- **False Positives/Negatives:** In irrigation context, FP = irrigated when not needed (waste), FN = missed irrigation (drought stress). Monitor rates.  
- **Timeliness:** LLM response latency (ms) and total decision time; system uptime.  
- **Energy Consumption:** Power used by sensors, MCU, pump. Especially if battery-operated.  
- **Model Metrics:** For each forecast model: MAPE/RMSE (continuous) and Precision/Recall (rain classification).  
- **User Satisfaction:** Qualitative feedback from farmer/testers.

# Model and Deployment Comparison

| Model Type       | Example       | Size | License   | Use Case           | Inference Requirement |
|------------------|---------------|------|-----------|--------------------|-----------------------|
| **LLM (edge)**   | Mistral-7B    | 7B   | Apache 2.0| On-prem agent      | ~8GB RAM; CPU/GPU     |
|                  | Qwen-4B       | 4B   | Apache 2.0| Lightweight agent  | ~4GB RAM; CPU         |
| **LLM (cloud)**  | Llama-70B     | 70B  | Meta CL   | High-end agent     | GPU (24GB+), 64GB RAM |
| **Forecast ML**  | XGBoost       | –    | Open      | Fast baseline      | Low compute (CPU)     |
|                  | LSTM (PyTorch)| –    | Open      | Time-series model  | GPU/CPU (training)    |

# Roadmap & Milestones

The project is broken into phases (see Gantt above). Key milestones:

- **M1:** Hardware assembled; basic data pipeline operational (sensors→DB).  
- **M2:** Forecasting models trained and validated on historical data.  
- **M3:** LLM agent integration with mock tools; basic irrigation decisions in simulation.  
- **M4:** Field integration; actuators controlled by agent; end-to-end tests.  
- **M5:** Evaluation completed (A/B trial data); thesis draft finished.

# Resources and Budget

- **Sensors/Actuators (~$150):** ESP32 dev board ($5), soil moisture sensor ($10), rain sensor ($5), DHT22 ($5), flow sensor ($7), solenoid valve & relay (~$50), wiring, enclosure.  
- **Gateway (~$50):** Raspberry Pi 4 (4GB) or equivalent.  
- **Compute:** Existing workstation (no extra cost) or cloud GPU for model training (e.g. AWS/GCP ~$0.50–1.50/hr). For example, a T4 GPU instance for 100 hours ≈ $100.  
- **Storage:** 100GB disk (cloud or local) for logs and models ($10–20).  
- **Software:** All open-source (Linux, Python, InfluxDB).  
- **Personnel:** ~1 FTE student + 1 supervisor.  
- **Total Budget Estimate:** <$1000 in hardware + cloud fees (if used).  

# Risks & Mitigations

- **Data Quality:** Sparse/noisy sensor data → Train models on-clean data; implement filtering (moving averages). Mitigation: periodic calibration of sensors; redundancy (multiple moisture sensors).  
- **Forecast Inaccuracy:** Wrong rain forecasts → Use conservative strategy (e.g. threshold override if forecast <80% but recent dry). Mitigation: update model frequently with new data; fallback to rule-based if confidence low.  
- **LLM Hallucination:** Agent gives irrelevant advice → Strict sandbox and prompt constraints; incorporate retrieval of domain docs (RAG) as context. Allow human override.  
- **Connectivity Outage:** No cloud access → Design for local failover (e.g. threshold-based irrigation if forecasts unreachable).  
- **Hardware Failure:** Sensor or pump breakdown → Alarm/logging; manual UI alerts.  
- **Security Breach:** Unauthorized pump activation → Use strong auth (token+TLS) and monitor logs. Revoke compromised keys immediately.  
- **Project Scope Creep:** Too many features planned → Prioritize core features (sensing, prediction, decision-making); defer advanced UI or additional sensors.

# References

- Kunt et al., “Development of IoT and AI Smart Irrigation” – uses ESP32, rain & moisture sensors, LSTM for irrigation.  
- Mabasha et al., “ML Efficacy in Smart Irrigation” – Decision Tree vs SVM, notes SVM has fewer false positives.  
- CottonBot (4D Farm) – LLM-RAG irrigation advisor; highlights combining sensor data with LLM tools for irrigation decisions (agentic architecture).  
- HiveMQ Blog, “MQTT vs HTTP” – MQTT outperforms HTTP for IoT (pub/sub, low overhead).  
- HiveMQ Blog, “MQTT vs CoAP” – MQTT (TCP) vs CoAP (UDP) trade-offs.  
- InfluxData Docs – Time-series retention (bucket retention period).  
- Arize AI Blog – Observability-driven sandboxing of LLM agents.  
- EncryptionConsulting – IoT security best practices: use TLS, sign firmware, unique keys.  
- Hugging Face Blog – Open-weight LLM models overview (licenses, sizes).

# Implementation Checklist

- [ ] Procure/test all hardware (sensors, MCU, valves).  
- [ ] Set up MQTT broker and time-series database.  
- [ ] Develop data ingestion scripts; verify sensor values in DB.  
- [ ] Train forecasting models; deploy as API endpoints.  
- [ ] Implement MCP tool APIs (soil, rain, history).  
- [ ] Configure LLM environment; write agent prompts and tool-selection logic.  
- [ ] Integrate LLM with tools; simulate decisions in code.  
- [ ] Develop actuator API; test safe ON/OFF commands.  
- [ ] Perform integration testing (hardware + software) in lab.  
- [ ] Conduct field deployment; run A/B irrigation trial.  
- [ ] Collect metrics, refine models/agent, document results.  

