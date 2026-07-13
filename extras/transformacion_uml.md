# Diagramas UML de la Fase de Transformación (ETL)

Este documento detalla el flujo lógico de los **5 pasos del proceso de Transformación** de los datos del CSV en [importador.py](file:///home/cazil/proyectos/bd3/importador.py). Cada paso cuenta con su respectivo diagrama de actividad en formato PlantUML para facilitar su entendimiento y presentación.

---

## 1. Selección de Columnas (Optimización de Memoria)

> [!NOTE]
> **Concepto:** Consiste en filtrar el DataFrame original en memoria para conservar únicamente las columnas requeridas por las 10 tablas del modelo físico de la base de datos, liberando inmediatamente de la RAM todas las columnas redundantes del CSV.

```plantuml
@startuml
skinparam monochrome true
skinparam roundcorner 10

title 1. Selección de Columnas (Optimización de Memoria)

start
:Cargar CSV original en DataFrame;
:Definir lista de columnas necesarias\n(Transaction_ID, Customer_ID, products, Date, Time, etc.);
:Filtrar DataFrame conservando solo columnas de la lista;
:Liberar de memoria RAM las columnas descartadas;
stop
@enduml
```

---

## 2. Tratamiento de Nulos

> [!NOTE]
> **Concepto:** Consiste en evaluar y depurar los registros del DataFrame para eliminar de forma preventiva cualquier fila que carezca de valores en campos obligatorios, previniendo fallos por restricciones de base de datos e integridad referencial.

```plantuml
@startuml
skinparam monochrome true
skinparam roundcorner 10

title 2. Tratamiento de Nulos

start
:Recibir DataFrame con columnas seleccionadas;
:Evaluar filas en columnas fundamentales:\n* ID Transacción (Transaction_ID)\n* ID Cliente (Customer_ID)\n* Productos (products)\n* Método de Pago (Payment_Method)\n* Categoría de Producto (Product_Category)\n* Precio Unitario (Amount)\n* Monto Total (Total_Amount)\n* Cantidad de Compras (Total_Purchases);
if (¿Algún campo esencial es NULL/Vacío?) then (Sí)
  :Descartar fila (dropna);
  :Registrar eliminación en log/consola;
else (No)
  :Mantener fila en el flujo;
endif
stop
@enduml
```

---

## 3. Formateo de Fecha y Hora

> [!NOTE]
> **Concepto:** Consiste en analizar y convertir las columnas temporales a tipos de datos nativos de fecha y hora estandarizados para MySQL, filtrando los registros con formatos corruptos o inválidos (`NaT`).

```plantuml
@startuml
skinparam monochrome true
skinparam roundcorner 10

title 3. Formateo de Fecha y Hora

start
:Recibir DataFrame limpio de nulos;
:Intentar convertir 'Date' usando formato mixto (format='mixed');
:Intentar convertir 'Time' usando formato '%H:%M:%S';
if (¿La conversión falló y generó valor corrupto (NaT)?) then (Sí)
  :Omitir registro / Fila descartada;
else (No)
  :Almacenar valores convertidos en parsed_date y parsed_time;
endif
stop
@enduml
```

---

## 4. Tratamiento de Duplicados (Mismo Producto y misma Hora)

> [!NOTE]
> **Concepto:** Consiste en agrupar y consolidar transacciones repetidas en donde se compró el mismo producto en el mismo momento, sumando sus cantidades individuales para evitar violaciones de clave primaria en la tabla de detalle.

```plantuml
@startuml
skinparam monochrome true
skinparam roundcorner 10

title 4. Tratamiento de Duplicados (Mismo Producto y misma Hora)

start
:Recibir DataFrame con datos formateados;
:Identificar registros con igual Producto (products) e igual Hora (parsed_time);
if (¿Existen registros repetidos del mismo producto a la misma hora?) then (Sí)
  :Agrupar registros por Producto y Hora (groupby);
  :Sumar las cantidades compradas (Total_Purchases);
  :Tomar el primer precio unitario (Amount);
  :Consolidar en un único registro de venta;
else (No)
  :Mantener los registros individuales sin cambios;
endif
stop
@enduml
```

---

## 5. Adaptabilidad (Transacciones en Momentos Distintos)

> [!NOTE]
> **Concepto:** Permite al script gestionar de forma dinámica los casos donde el mismo ID de transacción original se repite en fechas u horas distintas, asignándoles un sufijo secuencial (`-1`, `-2`) para mantener la unicidad física y evitar errores en la base de datos.

```plantuml
@startuml
skinparam monochrome true
skinparam roundcorner 10

title 5. Adaptabilidad (Transacciones en Momentos Distintos)

start
:Evaluar si un Transaction_ID se repite en diferentes fechas u horas;
if (¿El mismo Transaction_ID ocurre en fechas/horas distintas?) then (Sí)
  :Calcular número secuencial de ocurrencia (cumcount + 1);
  :Generar id_venta único agregando sufijo: "{Transaction_ID}-{secuencia}";
else (No)
  :Generar id_venta usando el ID de transacción original: "{Transaction_ID}";
endif
:Asociar id_venta único al flujo principal;
stop
@enduml
```
