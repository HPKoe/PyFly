# **Título del Proyecto:**
**"PyFly: Simulación de Vuelo 6-GDL de Implementos de Lanzamiento en Python"**

---

### **1. Objetivos del Proyecto**

*   **Objetivo General:** Desarrollar una simulación general de vuelo de seis grados de libertad (6-GDL) para implementos de lanzamiento (jabalina, disco, bala, martillo) que determine las condiciones de lanzamiento de máximo alcance.
*   **Objetivos Específicos:**
    1.  Implementar un **modelo de inercia de cascarón hueco** de la jabalina (punta, cuerpo, cola y empuñadura) conforme a las reglas de World Athletics.
    2.  Separar un **núcleo general** (ecuaciones de movimiento, integradores, entorno, viento) de los implementos, de modo que un implemento nuevo solo necesite su masa, inercia, modelo aerodinámico y regla de aterrizaje.
    3.  Establecer un mapeo matemático $F$ que relacione los parámetros de lanzamiento (velocidad, ángulos, giro) con el **alcance**.
    4.  Identificar las **condiciones óptimas de lanzamiento** y su robustez frente al viento y a errores de lanzamiento.

La fase de aceleración del lanzador y los datos medidos de atletas formaban parte de un plan anterior; fueron eliminados (ver `Doc/ResearchMemory.md`).

---

### **2. Tareas de Investigación**

*   **Modelación Inercial y Geométrica:** Validar las densidades y espesores del modelo de cascarón hueco, de modo que la masa, el centro de masa (COM) y los momentos de inercia ($I_{\parallel}, I_{\perp}$) cumplan las reglas.
*   **Caracterización Aerodinámica:** Recopilar datos de túnel de viento y CFD de los coeficientes de sustentación ($C_L$), arrastre ($C_D$) y momento ($C_M$) en función del ángulo de ataque ($\alpha$) para cada implemento, y comparar los modelos publicados.
*   **Validación:** Contrastar la simulación con lanzamientos publicados y datos de túnel de viento, ya que no se usan vuelos medidos.
*   **Estudio de Estabilidad y Giro:** Investigar la rigidez giroscópica del giro, su interacción con el momento de cabeceo y su efecto con viento cruzado en 3D; para el disco, si más giro es mejor.

---

### **3. Tareas de Desarrollo de Software (Python)**

El desarrollo se basa en **NumPy**, **SciPy** (integración y optimización) y **Matplotlib**.

*   **Núcleo:** ecuaciones de movimiento del sólido rígido con cuaterniones, integradores RK4 y adaptativos (`scipy.integrate.solve_ivp`), entorno y viento.
*   **Implementos:** jabalina, disco, bala y martillo, cada uno con sus propiedades, modelos aerodinámicos de la literatura y su regla de aterrizaje.
*   **Optimización:** una búsqueda general sobre cualquier conjunto de variables de lanzamiento que conserva todos los óptimos distintos.
*   **Módulo de Análisis de Flexibilidad:** correcciones por la vibración elástica de la jabalina y su efecto en el arrastre.

---

### **4. Resultados Esperados y Aplicación**

Mapas de alcance que muestren cómo depende la distancia de cada variable, como herramienta para el **diseño de equipamiento** (rigidez y ajuste del COM) y la **técnica** (ángulo de lanzamiento, ángulo de ataque, giro).
