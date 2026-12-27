# Architecture
```mermaid
flowchart LR
A[Files] --> B[Queue] --> C[Vision extraction, asia-south1] --> D[Fraud checks] --> E[Rules engine] --> F[Status API]
```
Data model: in-memory job {status, result}; duplicate index of file hashes and bill numbers.
Trade-offs: money is computed only in code, so it is repeatable and explainable; the LLM only reads documents. Unknown data or fraud goes to an officer (query). In-memory state is lost on restart.
Residency: model calls pinned to asia-south1; host the app in an Indian region too.
