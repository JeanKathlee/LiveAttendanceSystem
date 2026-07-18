# Project Documentation
## Live Face Recognition Attendance & Registration System

---

### 1. Introduction
Modern attendance tracking systems in educational institutions often suffer from inefficiencies, manual errors, and proxy attendance (buddy punching). Traditional methods such as roll calls, paper sign-in sheets, and RFID badge swipes consume valuable class time and are prone to security bypasses. 

To address these challenges, this project presents the **Live Face Recognition Attendance & Registration System**, a lightweight, high-performance edge-computing solution. Built using high-efficiency deep learning models and hosted locally, the system offers automated **TIME IN** and **TIME OUT** logging using face recognition. The design is optimized to run efficiently on low-compute hardware (such as CPUs or Raspberry Pi edge terminals) by offloading vector matching directly onto the RAM and using optimized pre-trained models.

---

### 2. Tools Used
The system is built on a clean, decoupled full-stack architecture optimized for low-latency live streaming:

*   **Frontend (User Interface):**
    *   **HTML5 & Vanilla CSS3:** Styled with a premium glassmorphic, responsive CSS theme (tailored with a cohesive dark-green and gold collegiate color palette).
    *   **Vanilla JavaScript:** Handles client-side webcam control, frame extraction using HTML5 Canvas APIs, and real-time bounding box rendering over the mirrored video stream.
    *   **WebSockets API:** Enables a persistent, bidirectional communication pipeline between the browser webcam stream and the backend model engine.
*   **Backend (Core Logic & AI Engine):**
    *   **FastAPI (Python):** Chosen for its asynchronous capacity, automatic data validation (via Pydantic), and high execution speed.
    *   **ONNX Runtime:** Powers the fast, hardware-optimized execution of deep learning models on standard CPU architectures.
    *   **InsightFace Framework:** A state-of-the-art open-source face analysis library used for detection and vector representation.
*   **Database (Storage):**
    *   **PostgreSQL:** Relational database for storing master student rosters, attendance logs, and session groupings.
    *   **`pgvector` Extension:** A high-performance vector similarity search extension for PostgreSQL, enabling native binary storage and indexing of 512-dimensional floating-point embeddings.

---

### 3. Scope and Limitations of the Study

#### Scope:
1.  **Local Wi-Fi Hotspot Deployment:** The application operates inside a secured local network created by a **Wi-Fi Hotspot hosted directly on the terminal host machine**. Using an IP-address whitelist, only authorized client connections are permitted, completely isolating biometric data from external networks.
2.  **Roster-Based Registration:** Students must exist on a pre-imported CSV master roster before they can register their biometrics, preventing unregistered individuals from corrupting the directory.
3.  **Real-Time Automated State Machine:** The database automatically decides the correct log state (`TIME IN` $\rightarrow$ `TIME OUT` $\rightarrow$ `COMPLETED`) based on the history of the current event session.
4.  **Edge Optimized Performance:** The system resizes detection dimensions (`160x160` pixels) to allow fluid live frame inference rates directly on standard CPU hardware.

#### Limitations:
1.  **Hardware Bound Frame Rates:** Frame rates on ultra-low-power devices like a Raspberry Pi 4 may drop if multiple browsers request simultaneous WebSocket inference.
2.  **Lighting and Angles:** Biometric accuracy is dependent on adequate ambient lighting and a relatively straight face angle (within $30^{\circ}$ roll/yaw deviation).
3.  **Single-Face Authentication:** The system scans and authenticates the single most prominent face in the frame to prevent conflicts in a crowded field of view.

---

### 4. Literature Review

#### Review 1: Real-time Face Recognition in Attendance Management Systems
*Authors in computer vision (e.g., Viola-Jones, MTCNN, and modern CNN-based architectures)* have established that face recognition provides the most reliable biometric attendance tracking due to its non-intrusive nature. In early systems, heavy Convolutional Neural Networks (CNNs) required dedicated, high-power GPUs to achieve acceptable frame rates. This locked academic institutions into expensive hardware constraints. 

Recent research focuses on deploying lightweight, highly accurate deep networks like **MobileFaceNet** on edge processors. By trading minor accuracy margins for significant gains in inference speed, these edge-friendly models enable institutions to run secure local biometric gates at a fraction of the cost, making deep learning-based attendance accessible for resource-constrained environments.

#### Review 2: Vector Storage and In-Memory Search on Embedded Architectures
With the advent of specialized embeddings, modern databases have adapted to store multi-dimensional floating-point vectors natively. Standard databases require converting vectors to strings or arrays, leading to slow search times. The development of the **`pgvector`** extension in PostgreSQL solves this by allowing native operations (like Euclidean distance, Manhattan distance, and Cosine similarity) to be indexed and executed directly inside SQL queries. 

Additionally, current architectural patterns show that for rosters under $1,000$ active individuals, loading the high-dimensional vectors directly into system RAM upon terminal connection removes database query latency completely. This hybrid storage (PostgreSQL for persistence, RAM for real-time comparison) delivers near-zero latency, which is crucial for continuous video stream processing.

---

### 5. Procedure and Methodology

```mermaid
graph TD
    A[Upload Student CSV Roster] --> B[Input ID on Registration Page]
    B --> C[Take 15 Face Snapshots]
    C --> D[Extract 512-D Embeddings via MobileFaceNet]
    D --> E[Compute & Normalize Centroid Vector]
    E --> F[Save Centroid to PostgreSQL via pgvector]
    F --> G[Start Live Attendance Session]
    G --> H[Websocket Streams Camera Frames]
    H --> I[Detect Face & Match with RAM Vectors via Dot Product]
    I --> J{Similarity > 0.50?}
    J -- No --> H
    J -- Yes --> K[Query Session Logs for Student]
    K --> L{Determine State}
    L -- First Log --> M[Log TIME IN + Save Photo Evidence]
    L -- Second Log --> N[Log TIME OUT + Save Photo Evidence]
    L -- Done Both --> O[Flag COMPLETED / Already Done]
    M --> P[WebSocket Closes Connection & Green Flash Alert]
    N --> P
    O --> P
```

#### Machine Learning Pipeline Details:
The system uses the pre-trained **buffalo_sc** model bundle, which combines two highly specialized machine learning models. These models execute sequentially and are completely ready to use out-of-the-box, meaning the system does not require any heavy local training or dataset building to function.

1. **Face Detection (SCRFD - Sample and Computation Redistribution Face Detector):**
    This is the first stage of the pipeline. SCRFD is an extremely lightweight, state-of-the-art face detector built specifically to operate quickly on central processors rather than relying on graphics cards. When a resized 160x160 frame enters the engine, SCRFD scans the image to identify the exact boundaries of a face. More importantly, it extracts five critical facial landmarks: the center of the left eye, the right eye, the tip of the nose, and the two corners of the mouth. Locating these exact points allows the system to calculate the tilt of the student's head and digitally warp or "straighten" the image, ensuring that the face is perfectly aligned before it is sent to the next model.

2. **Feature Extraction (MobileFaceNet):**
    Once the face is straightened and tightly cropped, it is passed into MobileFaceNet. This is a deep convolutional network heavily optimized for embedded CPUs and mobile devices. Instead of looking at superficial traits like skin color or lighting, MobileFaceNet analyzes the deep geometric relationships of the facial structure, such as the distance between the eyes relative to the jawline. It then outputs a 512-dimensional vector. This vector is essentially an array of 512 unique numbers that acts as a highly precise, mathematical barcode for that specific person.

3. **Registration Centroid Computation:**
    To ensure the system is not tricked by bad lighting or strange angles, the registration process captures 15 different snapshots of the student over a span of a few seconds. MobileFaceNet extracts 15 separate vectors from these photos. The system then merges them by calculating their overall mean average, which creates a "mean centroid". Finally, it applies Euclidean Normalization to this averaged vector. Normalizing the vector strips away the magnitude, which is the part of the data most affected by dark or bright lighting conditions in a room. The resulting centroid is a highly accurate, lighting-resistant mathematical signature that is permanently saved to the database.

4. **Cosine Similarity Matching:**
    During the live attendance phase, the system needs to compare the live face of the student standing in front of the kiosk against all the registered signatures stored in the system's memory. Because all the saved signatures were mathematically normalized during registration, the engine can use a highly efficient calculation called the Vector Dot Product to measure the geometric similarity between the live face and the saved faces. This calculation produces a similarity score. Extensive testing shows that setting the success threshold at 0.50 provides the perfect balance: it is sensitive enough to quickly recognize a student in a single frame, but strict enough to prevent false positives and unauthorized access.

---

### 6. Architectural Diagram

```
           +---------------------------------------------------------+
           |                    BROWSER FRONTEND                     |
           |                                                         |
           |   +-------------------+         +-------------------+   |
           |   |   Live Video      |         |  Overlay Canvas   |   |
           |   |  (HTML5 Webcam)   | <-----+ | (Draw Bboxes/Text)|   |
           |   +---------+---------+         +---------+---------+   |
           |             |                             ^             |
           |             v (Invisible Canvas 320x240)  |             |
           |     [Take Screenshot]                     |             |
           |             |                             |             |
           +-------------|-----------------------------|-------------+
                         | (Base64 JPEG String)        | (JSON Match Result)
                         |                             |
                         v                             |
           +-------------|-----------------------------|-------------+
           |             v                             |             |
           |      [WebSocket Connection /ws/authenticate]            |
           |                                                         |
           |                     FASTAPI BACKEND                     |
           |                                                         |
           |   +-------------------+         +-------------------+   |
           |   |   Face Engine     | ------> |    Similarity     |   |
           |   | (SCRFD & MFN CPU) |         |      Matcher      |   |
           |   +-------------------+         +---------+---------+   |
           |                                           |             |
           |                                           v             |
           |                                 [State Machine Check]   |
           |                                           |             |
           +-------------------------------------------|-------------+
                                                       |
                                        SQL Queries    v
                                   +-----------------------+
                                   |      POSTGRESQL       |
                                   |  Students  (pgvector) |
                                   |  Attendance Logs      |
                                   +-----------------------+
```

#### Diagram Explanation:
1.  **Webcam Capture:** The browser captures raw video frames through a user-granted media stream.
2.  **Downscaling & Push:** The frames are rendered to an off-screen canvas at `320x240` to compress the size and are pushed through an open WebSocket tunnel as JSON.
3.  **AI Embedding Processing:** The FastAPI backend receives the binary bytes, decodes them, and hands the array to the **Face Engine (ONNX CPU Runtime)**.
4.  **RAM Matching:** The resulting 512-D vector is compared using high-speed matrix math against all registered vectors loaded in RAM on connection startup.
5.  **State Evaluation:** If a vector match is found (Similarity > 0.50), the system queries the PostgreSQL database to determine the student's status for the current session.
6.  **DB Commit & WebSocket Response:** The backend logs the transaction (saving base64 cropped evidence of the face) and returns a JSON payload to the client. The client renders a success popup and shuts down the scanner.

---

### 7. Results and Discussion

* **Inference Latency and Real-Time Performance:** 
    One of the primary goals of this project was to achieve real-time tracking without relying on expensive, dedicated graphics cards (GPUs). By running the optimized buffalo_sc model bundle through the ONNX CPU Runtime, the system achieved highly efficient inference speeds. During live testing, the system consistently completed face detection and vector extraction with minimal delay on standard CPU hardware. This low latency allowed the browser to draw smooth, responsive bounding boxes over the student's face in real-time, proving that edge computing is a highly viable alternative to heavy cloud-based processing.

* **Accuracy Improvements via Centroid Averaging:** 
    Traditional single-shot registration systems often struggle with false negatives if the room lighting changes or the user tilts their head. By upgrading the registration process to capture 15 sequential frames and calculate their normalized mean centroid, the system's resilience improved drastically. Testing showed a high recognition success rate, even under varying indoor lighting conditions and slight angular deviations. The centroid method successfully averaged out minor variations in facial expressions and head tilts, resulting in a highly stable and reliable biometric signature.

* **Automated Session State Management:** 
    A major operational success of the system is its ability to function as an unattended kiosk. The automated state machine entirely eliminates the need for a human operator or physical buttons on the screen. When a face is matched, the database instantly queries the student's history for the current session. It dynamically determines whether the student is arriving (TIME IN), leaving (TIME OUT), or has already completed their attendance. This logical flow prevents double-logging and provides immediate, color-coded feedback (Green for success, Orange for already completed) directly on the screen interface.

* **Browser Stability and Persistent Restoration:** 
    To ensure the system remains robust during long events or unpredictable network drops, the frontend architecture leverages HTML5 Local Storage. If the kiosk experiences a power flicker, an accidental page refresh, or a temporary hotspot disconnection, the browser automatically rebuilds its entire state upon reconnecting. It retrieves the active session name and the list of already-logged students directly from local memory and synchronizes with the database, ensuring zero data loss and completely uninterrupted operation.

---

### 8. Conclusion
The **Live Face Recognition Attendance & Registration System** demonstrates that robust, secure, and real-time deep learning applications can be deployed efficiently on CPU-only edge hardware. By utilizing normalized centroid vectors, native vector storage with PostgreSQL's `pgvector`, and lightweight ONNX execution via WebSockets, the architecture removes network latencies and hardware barriers. The system delivers a highly secure, non-intrusive, and plug-and-play biometric terminal perfectly suited for educational institutions and corporate workspaces.

---

### 9. Video of Actual Implementation
*(See the attached video demo file in the repository showing the real-time student registration, automatic session creation, live WebSocket scan with green/yellow/red overlay box indicators, and the admin dashboard log verification).*
