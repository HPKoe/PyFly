# **Título del Proyecto:** 
**"Javelin Dynamics Suite: Plataforma Integrada de Modelación Biomecánica y Simulación de Vuelo 6-GDL en Python"**

---

### **1. Objetivos del Proyecto**

*   **Objetivo General:** Desarrollar un ecosistema computacional que integre la fase de aceleración del lanzador con un modelo de simulación de vuelo de seis grados de libertad (6-GDL) para optimizar el alcance horizontal.
*   **Objetivos Específicos:**
    1.  Implementar un **modelo de inercia de cascarón hueco** de tres segmentos (punta, cuerpo y empuñadura) que corrija las subestimaciones de modelos previos.
    2.  Modelar la **fase de aceleración** mediante funciones de forma para determinar los requisitos de fuerza y potencia mecánica del atleta.
    3.  Establecer un mapeo matemático $F$ que relacione los parámetros de lanzamiento ($v_0, \theta_0, \alpha_0, \phi_0, \omega$) con el **alcance horizontal** final.
    4.  Identificar las **condiciones óptimas de lanzamiento** y traducirlas en estrategias de entrenamiento realizables.

---

### **2. Tareas de Investigación**

*   **Modelación Inercial y Geométrica:** Investigar y validar las densidades y espesores de materiales (fibra de carbono, metales) para el modelo de cascarón hueco, asegurando que el centro de masas (COM) y los momentos de inercia ($I_{\parallel}, I_{\perp}$) coincidan con los estándares de la *World Athletics*.
*   **Caracterización Aerodinámica:** Recopilar y sintetizar datos experimentales de túneles de viento y CFD para integrar coeficientes de sustentación ($C_L$), arrastre ($C_D$) y momento ($C_M$) dependientes del ángulo de ataque ($\alpha$).
*   **Dinámica de la Aceleración:** Analizar la influencia del camino de aceleración ($s_{acc}$) y la velocidad inicial del *run-up* ($v_i$) en la velocidad de salida final ($v_0$), considerando la transferencia de energía en la cadena cinética.
*   **Estudio de Estabilidad y Giro:** Investigar el efecto de la rigidez giroscópica impartida por el giro axial ($\omega_{\parallel,0}$) y su interacción con el momento de cabeceo para estabilizar el vuelo en escenarios 3D con viento cruzado.

---

### **3. Tareas de Desarrollo de Software (Python)**

El desarrollo se basará en el uso de librerías científicas como **NumPy** para operaciones matriciales, **SciPy** para integración numérica y optimización, y **Matplotlib** para visualización de trayectorias.

*   **Módulo de Procesamiento de Datos:**
    *   Desarrollar scripts (e.g., `pyDatasetToCSV.py`) para estandarizar datos crudos provenientes de sensores IMU y plataformas de fuerza.
*   **Motor de Simulación Física:**
    *   Crear una clase `Javelin` que encapsule las propiedades físicas, el estado cinemático y las transformaciones de coordenadas entre el marco del cuerpo y el mundo.
    *   Implementar métodos para el cálculo de fuerzas y momentos aerodinámicos instantáneos basados en la presión dinámica y la orientación del proyectil.
*   **Módulo de Integración Numérica (Dynamics Engine):**
    *   Resolver las ecuaciones de movimiento del sólido rígido utilizando integradores de ODE (como `scipy.integrate.solve_ivp`) para escenarios de vuelo plano y 3D con *spin*.
*   **Algoritmo de Optimización:**
    *   Implementar rutinas de búsqueda (usando `scipy.optimize`) para hallar el $argmax(R)$, determinando los valores de $\theta_0$ y $\alpha_0$ que maximizan la distancia para una capacidad física dada del atleta.
*   **Módulo de Análisis de Flexibilidad:**
    *   Incorporar correcciones teóricas para la flexibilidad elástica de la jabalina y su impacto en el incremento del arrastre ($C_{D,flex}$) durante oscilaciones de alta frecuencia.

---

### **4. Resultados Esperados y Aplicación**

Este diseño permitirá generar **mapas de alcance** (Range Maps) que muestren la sensibilidad de la distancia a variables específicas, sirviendo como una herramienta de toma de decisiones tanto para el **diseño de equipamiento** (ajuste de rigidez y COM) como para el **entrenamiento técnico** (optimización del ángulo de ataque y la velocidad de carrera).
