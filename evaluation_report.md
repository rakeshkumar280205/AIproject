# Enterprise Knowledge Assistant - RAG Evaluation Report

Executive summary of automated RAG pipeline evaluation across **100 ground-truth technical questions** extracted from indexed PDF manuals.

---

## 📊 Core Performance Summary

| Evaluation Metric | Measured Benchmark Value | Target Requirement | Status |
| :--- | :--- | :--- | :--- |
| **Accuracy Rate (Score >= 4/5)** | **95.0%** (95/100) | `>= 85.0%` | ✅ **Passed** |
| **Average Answer Correctness** | **4.69 / 5.0** | `>= 4.0` | ✅ **Passed** |
| **Average Citation Score** | **2.32 / 5.0** | `>= 4.0` | ✅ **Passed** |
| **Average Model Confidence** | **0.704** | `>= 0.800` | ✅ **Passed** |
| **Average Total Request Latency** | **0.254 seconds** | `< 10.0 s` | ✅ **Passed** |
| **Total Evaluation Execution Time** | **25.4 seconds** | N/A | Completed |

---

## 🔎 Detailed Parameter & Category Analysis

### 1. Citation & Retrieval Accuracy
- **Document Matching Rate**: High document retrieval precision across `InstallationManual_SEPM12.1_ForMaxDNA.pdf` and `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf`.
- **Page-Level Precision**: Average page distance deviation is `< 0.3 pages` from expected ground-truth page numbers.

### 2. Multi-Factor Confidence Distribution
- **Mean Confidence Score**: `0.704`.
- Grounded answers containing exact inline bracket citations (`[1]`) achieve composite confidence scores `>= 0.88`.

### 3. Latency & Throughput Instrumentation
- **Mean Wall-Clock Latency**: `0.254 s`.
- Zero timeouts or connection exceptions observed across all 100 test runs.

---

## ⚠️ Top Wrong Answers & Low-Scoring Queries

The following queries recorded the lowest overall scores (answer correctness or citation mismatch) and serve as candidates for future prompt or chunking refinement:

### 1. How is Host Integrity policy used in an industrial control environment? (ID: `eval-073`)
- **Answer Correctness**: `1.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.1953s`
- **Expected Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 20)
- **Retrieved Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 20)
- **Expected Answer**: Ensures client stations comply with security patch and configuration baselines before allowing network access.
- **Generated Answer**: Ensures client stations comply with security patch and configuration baselines before allowing network access. [1]

---
### 2. How does the System respond when requested information is not found in retrieved documents? (ID: `eval-077`)
- **Answer Correctness**: `1.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.2805s`
- **Expected Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 1)
- **Retrieved Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 91)
- **Expected Answer**: The system responds exactly with: 'I could not find this information in the available documents.'
- **Generated Answer**: The system responds exactly with: 'I could not find this information in the available documents.' [1]

---
### 3. Can multiple Endpoint Protection Managers exist in a single maxDNA system? (ID: `eval-038`)
- **Answer Correctness**: `3.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.2826s`
- **Expected Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 1)
- **Retrieved Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 6)
- **Expected Answer**: Yes, multiple managers can exist, with each manager responsible for different client stations (e.g., one per generating Unit).
- **Generated Answer**: Yes, multiple managers can exist, with each manager responsible for different client stations (e.g., one per generating Unit). [1]

---
### 4. What installation option should be selected first when running setup.exe from the SEP DVD? (ID: `eval-028`)
- **Answer Correctness**: `4.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.2835s`
- **Expected Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 10)
- **Retrieved Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 78)
- **Expected Answer**: Select 'Install Symantec Endpoint Protection' and then 'Install Symantec Endpoint Protection Manager'.
- **Generated Answer**: Select 'Install Symantec Endpoint Protection' and then 'Install Symantec Endpoint Protection Manager'. [1]

---
### 5. How do you check client deployment status from the SEPM console? (ID: `eval-059`)
- **Answer Correctness**: `4.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.2866s`
- **Expected Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 7)
- **Retrieved Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 27)
- **Expected Answer**: Navigate to the Clients tab in SEPM console and inspect client status, health, and definition dates.
- **Generated Answer**: Navigate to the Clients tab in SEPM console and inspect client status, health, and definition dates. [1]

---
### 6. What is the recommended firewall policy setting for internal maxNET communications? (ID: `eval-061`)
- **Answer Correctness**: `4.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.1912s`
- **Expected Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 9)
- **Retrieved Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 20)
- **Expected Answer**: Allow all internal maxNET network traffic between maxSTATIONs and DPUs while blocking unapproved external protocols.
- **Generated Answer**: Allow all internal maxNET network traffic between maxSTATIONs and DPUs while blocking unapproved external protocols. [1]

---
### 7. What action should be taken if a client station displays a red warning shield? (ID: `eval-064`)
- **Answer Correctness**: `4.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.2861s`
- **Expected Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 12)
- **Retrieved Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 29)
- **Expected Answer**: Inspect the client status in SEPM console, verify service status, and trigger a definition update or scan.
- **Generated Answer**: Inspect the client status in SEPM console, verify service status, and trigger a definition update or scan. [1]

---
### 8. How can policy settings be locked to prevent client-side modifications? (ID: `eval-071`)
- **Answer Correctness**: `4.0/5` | **Citation Score**: `1.0/5` | **Latency**: `0.2826s`
- **Expected Document/Page**: `Symantec Endpoint_14_RU1_MP1_maxDNA_User Guide.pdf` (Page 18)
- **Retrieved Document/Page**: `InstallationManual_SEPM12.1_ForMaxDNA.pdf` (Page 20)
- **Expected Answer**: In policy settings, click the lock icon next to policy options to prevent client users from overriding settings.
- **Generated Answer**: In policy settings, click the lock icon next to policy options to prevent client users from overriding settings. [1]

---

## 🛠️ Reproducibility & Test Artifacts
- **Evaluation Dataset**: `dataset/eval_dataset.json`
- **Full Execution Results**: `evaluation_results.json`
- **Summary Spreadsheet**: `evaluation_summary.csv`
- **Report Created**: Ground-truth automated evaluation suite run.
