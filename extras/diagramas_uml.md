@startuml
skinparam handwritten false
skinparam roundcorner 10
skinparam linetype ortho

package "FASE 1: EXTRACCIÓN" #LightBlue {
  [datostiendas.csv] --> [Lectura de CSV en Pandas] : "Carga de datos planos en memoria"
}

package "FASE 2: TRANSFORMACIÓN" #LightYellow {
  [Lectura de CSV en Pandas] --> [Filtrar Nulos] : "Eliminar registros con\nvalores nulos en campos clave"
  
  [Filtrar Nulos] --> [Convertir Fechas y Horas] : "Parsear formatos de fecha/hora\ny eliminar registros NaT"
  
  [Convertir Fechas y Horas] --> [Deduplicar Catálogos] : "Deduplicar Clientes y Productos\npara evitar colisiones de IDs"
  
  [Deduplicar Catálogos] --> [Resolver Registros Duplicados] : "Generar id_venta único con sufijos (-X)\ny agrupar detalles de venta repetidos"
}

package "FASE 3: CARGA MASIVA" #LightGreen {
  [.env] --> [Configuración de Conexión] : "Carga de credenciales de servidor"
  
  [Configuración de Conexión] --> [Creación SQL (DDL)] : "Establece conexión a MySQL\ny crea Base de Datos / 10 Tablas"
  
  [Creación SQL (DDL)] --> [Vaciado de Tablas (TRUNCATE)] : "Limpia registros previos"
  
  [Resolver Registros Duplicados] --> [Inserción por Lotes (Chunks de 10k)] : "SQLAlchemy Core Bulk Ingest"
  
  [Vaciado de Tablas (TRUNCATE)] --> [Inserción por Lotes (Chunks de 10k)] : "Garantiza orden de claves foráneas"
  
  [Inserción por Lotes (Chunks de 10k)] --> [Base de Datos: tiendaPanDulce] : "Poblado final de las 10 tablas"
}

@enduml
