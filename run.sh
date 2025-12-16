set -e

if [ ! -d "venv" ]; then
  python3 -m venv venv
fi

source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt

export FLASK_APP=app.py
export FLASK_RUN_PORT=8000
flask run
