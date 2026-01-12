# Desafío Técnico Cybersecurity Analyst

- Dentro de cada carpeta se encuentran los archivos de log y screenshots con los resultados de la ejecución.
- Utilicé Github Copilot como asistente para el desarrollo

## Entra ID

### Ejecución

Instalar dependencias:

```bash
python -m pip install python-dotenv
```

Ejecutar el script pasando la ruta al CSV como argumento.

```bash
# Alta y RBAC Inicial
py .\abm_entraid.py .\data\empleados_ejecucion_1.csv

# Gestión de Cambios
py .\abm_entraid.py .\data\empleados_ejecucion_2.csv

# Baja
py .\abm_entraid.py .\data\empleados_ejecucion_3.csv
```

### Consideraciones

- Configurar el archivo `.env` con las credenciales de MS Graph antes de ejecutar el script.
- Si la columna "Puesto" está vacía en el CSV, se asume que se solicita la baja del usuario.
- Se asume que los datos en el CSV son correctos y no contienen caracteres que requieran ser filtrados.

## AWS

Se crearon 2 usuarios para las pruebas:

- **bot_si** (2 access keys)
- **portal_si** (1 access key)

El script se ejecuta en una Lambda y retorna un JSON con los resultados.


## Integración sugerida con n8n

1. Se sube el archivo CSV a un servicio de almacenamiento (S3, FTP, etc.) y se invoca el endpoint de n8n

2. n8n detecta el evento a traves un Webhook y recibe un JSON con la url para descargar el archivo csv

3. n8n ejecuta el script en python, el cual descarga el csv, lo procesa y genera el archivo de log correspondiente

4. n8n sube el archivo de log a un bucket y simultaneamente envía un mail de notificación con el archivo adjunto

<img width="782" height="436" alt="image" src="https://github.com/user-attachments/assets/090fc718-d3ac-4695-91d3-ba13956a619b" />

