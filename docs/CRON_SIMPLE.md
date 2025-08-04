# Configuración Simple de Cron para Polygon ETL

Esta es una guía simplificada para configurar trabajos cron que ejecuten el pipeline ETL diariamente.

## Configuración Rápida

### 1. Hacer el script ejecutable

```bash
chmod +x scripts/simple-daily-etl.sh
```

### 2. Configurar variables de entorno

Crear archivo `.env` en el directorio raíz del proyecto:

```env
POLYGON_API_KEY=tu_api_key_aqui
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=tu_base_de_datos
POSTGRES_USER=tu_usuario
POSTGRES_PASSWORD=tu_contraseña

# Opcionales
POSTGRES_SCHEMA=public
ETL_TABLE=day_aggregates
ETL_WORKERS=4
```

### 3. Configurar cron job

```bash
# Editar crontab
crontab -e

# Agregar esta línea para ejecutar todos los días a las 7:00 AM
0 7 * * * /ruta/completa/al/proyecto/scripts/simple-daily-etl.sh >> /tmp/polygon-etl.log 2>&1
```

## Ejemplos de Horarios Cron

```bash
# Todos los días a las 6:30 AM
30 6 * * * /ruta/al/script/simple-daily-etl.sh >> /tmp/polygon-etl.log 2>&1

# Solo días de semana (Lunes-Viernes) a las 7:00 AM
0 7 * * 1-5 /ruta/al/script/simple-daily-etl.sh >> /tmp/polygon-etl.log 2>&1

# Dos veces al día: 7:00 AM y 2:00 PM, solo días de semana
0 7,14 * * 1-5 /ruta/al/script/simple-daily-etl.sh >> /tmp/polygon-etl.log 2>&1
```

## Uso del Script

### Ejecución automática (cron)

```bash
# Se ejecuta para el día hábil anterior
./scripts/simple-daily-etl.sh
```

### Ejecución manual con fecha específica

```bash
# Para una fecha específica
./scripts/simple-daily-etl.sh 2024-01-15
```

## Monitoreo

### Ver logs

```bash
# Ver los últimos logs
tail -f /tmp/polygon-etl.log

# Ver logs de hoy
grep "$(date +%Y-%m-%d)" /tmp/polygon-etl.log
```

### Verificar cron jobs

```bash
# Ver cron jobs actuales
crontab -l

# Ver logs del sistema cron
sudo grep CRON /var/log/syslog
```

## Personalización

Para cambiar la tabla o esquema, edita las variables en `.env`:

```env
# Para datos de minutos en lugar de diarios
ETL_TABLE=minute_aggregates

# Para un esquema diferente
POSTGRES_SCHEMA=market_data

# Para más workers paralelos
ETL_WORKERS=8
```

## Datos de Minutos

Para crear un job separado para datos de minutos, crea otro script o modifica el comando cron:

```bash
# En crontab, para datos de minutos a las 6:00 AM
0 6 * * 1-5 cd /ruta/al/proyecto && python3 -m polygon_etl.cli pipeline --start-date $(date -d "1 day ago" +\%Y-\%m-\%d) --end-date $(date -d "1 day ago" +\%Y-\%m-\%d) --schema public --table minute_aggregates --granularity minute >> /tmp/polygon-etl-minute.log 2>&1
```

## Solución de Problemas

### El script no encuentra el CLI

Asegúrate de que polygon-etl esté instalado:

```bash
pip install -e .
# o
pip install polygon-etl
```

### Variables de entorno no se cargan

Verifica que el archivo `.env` esté en el directorio correcto y tenga el formato adecuado.

### Permisos

```bash
# Hacer el script ejecutable
chmod +x scripts/simple-daily-etl.sh

# Verificar que cron puede escribir en el archivo de log
touch /tmp/polygon-etl.log
chmod 666 /tmp/polygon-etl.log
```
