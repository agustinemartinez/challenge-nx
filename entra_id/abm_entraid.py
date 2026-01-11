import csv
import requests
import os
import logging
import argparse
import time
from dotenv import load_dotenv

load_dotenv()

TENANT_ID = os.getenv("TENANT_ID")
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")

GRAPH_URL = "https://graph.microsoft.com/v1.0"
PRIMARY_DOMAIN = "amartineznxhotmail.onmicrosoft.com"

GROUP_PREFIX = "Rol-"

# Graph API session
session = requests.Session()

# Logger setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("abm_entraid.log", mode="a"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger()


def get_access_token():
    url = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token"
    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials"
    }
    response = requests.post(url, data=data)
    if response.status_code != 200:
        logger.error(f"Error fetching access token ({response.status_code}): {response.text}")
        return None
    access_token = response.json()["access_token"]
    return access_token


def get_user_by_displayname(displayname):
    params = {"$filter": f"displayName eq '{displayname}'"}
    response = session.get(f"{GRAPH_URL}/users", params=params)
    response.raise_for_status()
    users = response.json()["value"]
    return users[0] if users else None


def generate_user_nickname(nombre, apellido):
    return f"{nombre.lower()}.{apellido.lower()}"


def generate_email(nombre, apellido):
    return f"{nombre.lower()}.{apellido.lower()}@{PRIMARY_DOMAIN}"


def generate_pwd():
    return "TempP@ssw0rd123!"


def generate_group_name(puesto):
    return f"{GROUP_PREFIX}{puesto}".replace(" ", "_")


def generate_displayname(nombre, apellido):
    return f"{apellido}, {nombre}"


def create_user(nombre, apellido, departamento, puesto):
    displayname = generate_displayname(nombre, apellido)
    email = generate_email(nombre, apellido)
    pwd = generate_pwd()
    mailNickname = generate_user_nickname(nombre, apellido)
    payload = {
        "accountEnabled": True,
        "displayName": displayname,
        "mailNickname": mailNickname,
        "userPrincipalName": email,
        "department": departamento,
        "jobTitle": puesto,
        "passwordProfile": {
            "forceChangePasswordNextSignIn": True,
            "password": pwd
        }
    }

    response = session.post(f"{GRAPH_URL}/users", json=payload)
    if response.status_code != 201:
        logger.error(f"Error creando usuario {displayname} ({response.status_code}): {response.text}")
        return
    
    user_id = response.json()["id"]
    logger.info(f"Usuario creado: {email}")
    group_id = get_or_create_group(puesto)
    if group_id:
        add_user_to_group(user_id, group_id)


def update_user(user_id, puesto):
    # Actualizar el atributo JobTitle
    payload = {
        "jobTitle": puesto
    }
    response = session.patch(f"{GRAPH_URL}/users/{user_id}", json=payload)
    if response.status_code == 204:
        logger.info(f"Usuario {user_id} actualizado con puesto {puesto}")
    else:
        logger.error(f"Error actualizando usuario {user_id} ({response.status_code}): {response.text}")

    # Retirar del grupo antiguo y agregar al nuevo
    new_group_id = get_or_create_group(puesto)
    user_current_groups = get_user_groups(user_id)
    if len(user_current_groups) > 0:
        assigned_group = user_current_groups[0]
        assigned_group_id = assigned_group["id"]
        if new_group_id != assigned_group_id:
            remove_user_from_group(user_id, assigned_group_id)

    if new_group_id:
        add_user_to_group(user_id, new_group_id)


def get_user_groups(user_id):
    response = session.get(f"{GRAPH_URL}/users/{user_id}/memberOf")
    response.raise_for_status()
    groups = response.json()["value"]
    # Filtrar solo el grupo que comienza con "Rol-"
    return list(filter(lambda g: g["displayName"].startswith(GROUP_PREFIX), groups))


def get_or_create_group(puesto):
    group_name = generate_group_name(puesto)

    params = {"$filter": f"displayName eq '{group_name}'"}
    response = session.get(f"{GRAPH_URL}/groups", params=params)
    response.raise_for_status()

    groups = response.json()["value"]
    if len(groups) > 0:
        group_id = groups[0]["id"]
        return group_id

    # Crear grupo
    payload = {
        "displayName": group_name,
        "mailEnabled": False,
        "securityEnabled": True,
        "mailNickname": group_name,
    }
    response = session.post(f"{GRAPH_URL}/groups", json=payload)
    if response.status_code != 201:
        logger.error(f"Error creando grupo {group_name} ({response.status_code}): {response.text}")
        return None

    group_id = response.json()["id"]
    logger.info(f"Grupo creado: {group_name} ({group_id})")
    # Agrego un timeout para que el grupo este disponible para asignar
    time.sleep(20)
    return group_id


def add_user_to_group(user_id, group_id):
    payload = {
        "@odata.id": f"{GRAPH_URL}/directoryObjects/{user_id}"
    }
    response = session.post(f"{GRAPH_URL}/groups/{group_id}/members/$ref", json=payload)
    if response.status_code == 204:
        logger.info(f"Usuario {user_id} agregado al grupo {group_id}")
    elif response.status_code == 400 and "added object references already exist" in response.text:
        logger.info(f"Usuario {user_id} ya es miembro del grupo {group_id}")
    else:
        logger.error(f"Error agregando usuario {user_id} al grupo {group_id} ({response.status_code}): {response.text}")


def remove_user_from_group(user_id, group_id):
    response = session.delete(f"{GRAPH_URL}/groups/{group_id}/members/{user_id}/$ref")
    if response.status_code == 204:
        logger.info(f"Usuario {user_id} removido del grupo {group_id}")
    else:
        logger.error(f"Error al remover el usuario {user_id} del grupo {group_id} ({response.status_code}): {response.text}")


def disable_user(user_id):
    # Deshabilitar cuenta
    payload = {
        "accountEnabled": False,
    }
    response = session.patch(f"{GRAPH_URL}/users/{user_id}", json=payload)
    if response.status_code == 204:
        logger.info(f"Usuario {user_id} deshabilitado")
    else:
        logger.error(f"Error deshabilitando usuario {user_id} ({response.status_code}): {response.text}")

    # Revocar sesiones
    response = session.post(f"{GRAPH_URL}/users/{user_id}/revokeSignInSessions")
    if response.status_code == 200:
        logger.info(f"Sesiones revocadas para usuario {user_id}")
    else:
        logger.error(f"Error revocando sesiones al usuario {user_id} ({response.status_code}): {response.text}")


def process_empleados_csv(filepath=None):
    # Default path: ./empleados.csv
    if filepath is None:
        filepath = os.path.join(os.path.dirname(__file__), "empleados.csv")

    if not os.path.exists(filepath):
        logger.error(f"CSV file not found: {filepath}")
        return

    access_token = get_access_token()
    if not access_token:
        return
    
    session.headers.update({"Authorization": f"Bearer {access_token}"})

    with open(filepath, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            try:
                nombre = row["Nombre"].strip()
                apellido = row["Apellido"].strip()
                departamento = row["Departamento"].strip()
                puesto = row["Puesto"].strip()
                displayname = generate_displayname(nombre, apellido)
                user = get_user_by_displayname(displayname)
                if not user:
                    # Alta
                    create_user(nombre, apellido, departamento, puesto)
                else:
                    user_id = user["id"]
                    if puesto == "":
                        # Baja
                        disable_user(user_id)
                    else:
                        # Cambio de rol
                        update_user(user_id, puesto)
            except Exception as e:
                logger.error(f"Error processing row {row}: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process empleados CSV (default: empleados.csv in script directory)")
    parser.add_argument("filepath", nargs="?", default=None, help="Path to empleados.csv (optional)")
    args = parser.parse_args()
    process_empleados_csv(args.filepath)
