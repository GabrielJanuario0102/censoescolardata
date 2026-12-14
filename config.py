import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / '.env')
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_NAME = os.getenv('DB_NAME', 'censoescolar')
DB_USER = os.getenv('DB_USER', 'postgres')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_PORT = os.getenv('DB_PORT', '5435')
ESTADOS = [uf.strip().upper() for uf in os.getenv('CENSO_ESTADOS', 'AL,BA,CE,MA,PB,PE,PI,RN,SE,ES,MG,RJ,SP').split(',') if uf.strip()]
