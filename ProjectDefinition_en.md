# **Project Title:**
**"PyFly: 6-DOF Flight Simulation of Throwing Implements in Python"**

---

### **1. Project Objectives**

*   **General Objective:** To develop a general six-degree-of-freedom (6-DOF) flight simulation of throwing implements (javelin, discus, shot put, hammer) that finds the release conditions giving the greatest distance.
*   **Specific Objectives:**
    1.  Implement a **hollow shell inertia model** of the javelin (tip, shaft, tail and grip) that matches the World Athletics rules.
    2.  Separate a **general core** (equations of motion, integrators, environment, wind) from the implements, so that a new implement only needs its mass, inertia, aerodynamic model and landing rule.
    3.  Establish a mathematical mapping $F$ that relates the release parameters (speed, angles, spin) to the **distance**.
    4.  Identify **optimal release conditions** and how robust they are against wind and release errors.

The acceleration phase of the thrower and the measured athlete data were part of an earlier plan; they were removed (see `Doc/ResearchMemory.md`).

---

### **2. Research Tasks**

*   **Inertial and Geometric Modeling:** Validate material densities and wall thicknesses of the hollow shell model, so that mass, centre of mass (COM) and moments of inertia ($I_{\parallel}, I_{\perp}$) agree with the rules.
*   **Aerodynamic Characterization:** Compile wind tunnel and CFD data for lift ($C_L$), drag ($C_D$) and moment ($C_M$) coefficients as functions of the angle of attack ($\alpha$), for every implement, and compare the published models.
*   **Validation:** Check the simulation against published throws and wind tunnel data, since no measured flights are used.
*   **Stability and Spin Study:** Investigate the gyroscopic stiffness from spin, its interaction with the pitching moment, and its effect in 3D crosswind; for the discus, whether more spin is better.

---

### **3. Software Development Tasks (Python)**

Development relies on **NumPy**, **SciPy** (integration and optimization) and **Matplotlib**.

*   **Core:** rigid-body equations of motion with quaternions, RK4 and adaptive integrators (`scipy.integrate.solve_ivp`), environment and wind.
*   **Implements:** javelin, discus, shot put and hammer, each with its properties, aerodynamic models from the literature and its landing rule.
*   **Optimization:** a general search over any set of release variables that keeps every distinct optimum.
*   **Flexibility Analysis Module:** corrections for the elastic vibration of the javelin and its effect on drag.

---

### **4. Expected Outcomes and Application**

Range maps that show how the distance depends on each variable, as a tool for **equipment design** (stiffness and COM tuning) and **technique** (release angle, angle of attack, spin).
