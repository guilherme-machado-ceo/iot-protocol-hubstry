# Harmonic IoT Protocol - Test Cases

[![Language: PT](https://img.shields.io/badge/lang-PT-green.svg)](../pt/Tests.md)
| **EN**

This document outlines the test cases for the Harmonic IoT Protocol based on the
approved Product Requirements Document (PRD).

## 1. Functional Test Cases

- **Test Case ID:** TC-FR-001
  - **Requirement ID:** FR1
  - **Test Scenario:** Verify Fundamental Frequency (f₀) Synchronization
  - **Test Steps:** 1. Designate one node as the Master. 2. Configure the Master
    to broadcast f₀ = 1 kHz. 3. Power on three Slave nodes. 4. Query the
    synchronized frequency of each Slave node.
  - **Expected Result:** All three Slave nodes report a synchronized frequency
    of 1 kHz within a +/- 0.1% tolerance.
- **Test Case ID:** TC-FR-002
  - **Requirement ID:** FR2
  - **Test Scenario:** Verify Harmonic Channel to Function Mapping
  - **Test Steps:** 1. Configure the network with f₀ = 1kHz. 2. Map H2 (2kHz) to
    "read_temperature" on Device A. 3. Map H3 (3kHz) to "toggle_led" on Device
    B. 4. Send a generic "read" command on H3. 5. Send a "toggle" command on H2.
  - **Expected Result:** Device B (LED) does not respond. Device A (temp) does
    not respond. The system correctly isolates functions to their mapped
    harmonics.
- **Test Case ID:** TC-FR-003
  - **Requirement ID:** FR3 & FR4
  - **Test Scenario:** Test End-to-End Harmonic Encoding and Decoding
  - **Test Steps:** 1. Configure network with f₀ = 1kHz. 2. Assign Device A to
    H4 (4kHz). 3. Instruct Device A to transmit the value "123". 4. A Gateway
    node listens for all harmonic traffic.
  - **Expected Result:** The Gateway correctly isolates the signal on H4 and
    decodes the payload as "123". No data is detected on other harmonics from
    Device A.
- **Test Case ID:** TC-FR-004
  - **Requirement ID:** FR5
  - **Test Scenario:** Verify Omnichannel Routing
  - **Test Steps:** 1. A LoRa sensor (Device L) is on H5. A Wi-Fi actuator
    (Device W) is on H10. 2. Device L transmits sensor data on H5. 3. Configure
    the Gateway to route any data from H5 to H10.
  - **Expected Result:** The Gateway receives the LoRa transmission on H5,
    decodes it, re-encodes it, and transmits it to Device W over Wi-Fi on H10.
- **Test Case ID:** TC-FR-005
  - **Requirement ID:** FR6
  - **Test Scenario:** Test Harmonic Signature Authentication
  - **Test Steps:** 1. Define Device A's signature as a simultaneous
    transmission on H2 and H7. 2. Device A transmits a valid payload on H2 and
    H7. 3. A rogue Device B attempts to transmit on H2 only.
  - **Expected Result:** The Gateway accepts the transmission from Device A. The
    Gateway rejects or flags the transmission from Device B as
    "unauthenticated".
- **Test Case ID:** TC-FR-006
  - **Requirement ID:** FR7
  - **Test Scenario:** Test Spectral Intrusion Detection
  - **Test Steps:** 1. Establish a valid network using H2, H3, and H4. 2.
    Introduce a rogue transmitter broadcasting a strong signal on H5 (an
    unassigned channel).
  - **Expected Result:** The Gateway's monitoring system immediately flags an
    "Unauthorized Spectral Event" on frequency 5 * f₀.

## 2. Non-Functional Test Cases

- **Test Case ID:** TC-NFR-001
  - **Requirement ID:** NFR1
  - **Test Scenario:** Test Robustness Against Interference
  - **Test Steps:** 1. Set up a communication link on H3 (3kHz). 2. Introduce a
    known interfering RF signal at 3.1 kHz. 3. Transmit 10,000 packets.
  - **Expected Result:** The Bit Error Rate (BER) remains below the specified
    acceptable threshold (e.g., < 10^-5), demonstrating the protocol's ability
    to reject adjacent-frequency noise.
- **Test Case ID:** TC-NFR-002
  - **Requirement ID:** NFR2
  - **Test Scenario:** Test Scalability of Harmonic Channels
  - **Test Steps:** 1. Configure a network and simulate the addition of devices
    on 1,000 different harmonic channels. 2. Command a transmission from a
    device on H999.
  - **Expected Result:** The system successfully processes the transmission on
    H999 without significant increase in latency or processing load on the
    gateway.
- **Test Case ID:** TC-NFR-003
  - **Requirement ID:** NFR3
  - **Test Scenario:** Measure Real-Time Latency
  - **Test Steps:** 1. Trigger a sensor event on Device A. 2. Measure the time
    from the trigger to the successful reception and decoding of the data at the
    Gateway.
  - **Expected Result:** The total end-to-end latency is less than 50ms.

## 3. Implementation Test Cases

- **Test Case ID:** TC-IMP-001
  - **Requirement ID:** DS1
  - **Test Scenario:** Verify C++ Prototype Compilation
  - **Test Steps:** 1. Navigate to the `src/` directory. 2. Run the build
    command (e.g., `make` or `g++`).
  - **Expected Result:** The C++ prototype code compiles successfully without
    errors or warnings.
