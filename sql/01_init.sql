-- Se ejecuta solo la primera vez que arranca el contenedor de PostgreSQL.
-- Base de datos de metadatos de Airflow, separada de la de Pizarra IA.
CREATE DATABASE airflow;

-- Esquemas Medallón en la base de datos de Pizarra IA.
\connect pizarra
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
