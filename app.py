import os
import json
import pandas as pd
from flask import Flask, request, redirect, url_for, render_template, jsonify
from werkzeug.utils import secure_filename

# --- Конфигурация ---
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB limit
ALLOWED_EXTENSIONS = {'xlsx', 'csv', 'xls'} # Добавил xls
ADMIN_SECRET_KEY = 'super_secret_admin_key_for_demo' # В реальном приложении это должно быть в .env

# Глобальная переменная для хранения данных каталога
CATALOG_DATA_FILE = 'catalog_data.json'

def load_catalog_data():
    """Загружает данные каталога из JSON-файла."""
    try:
        with open(CATALOG_DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def save_catalog_data(data):
    """Сохраняет данные каталога в JSON-файл."""
    with open(CATALOG_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

# Создаем папку для загрузок, если ее нет
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def process_file(filepath):
    """Читает файл (xlsx, xls или csv) и возвращает список словарей с данными."""
    try:
        ext = filepath.rsplit('.', 1)[1].lower()
        if ext in ['xlsx', 'xls']:
            # Используем openpyxl, так как xlrd не устанавливается
            df = pd.read_excel(filepath, engine='openpyxl')
        elif ext == 'csv':
            # Пытаемся определить разделитель и кодировку
            try:
                df = pd.read_csv(filepath, encoding='utf-8', sep=';')
            except Exception:
                try:
                    df = pd.read_csv(filepath, encoding='cp1251', sep=';')
                except Exception:
                    df = pd.read_csv(filepath, encoding='utf-8') # По умолчанию ','
        else:
            return None

        # Убедимся, что у нас есть 6 столбцов, как в примере
        if len(df.columns) > 6:
            df = df.iloc[:, :6]
        
        # Переименовываем столбцы для удобства и стандартизации
        df.columns = ['ID', 'Название', 'Фото', 'Цена', 'Тип_контейнера', 'Класс_качества']

        # Разделяем строку с фото на список URL-адресов и создаем превью
        df['Фото'] = df['Фото'].astype(str).apply(lambda x: [url.strip() for url in x.split(',') if url.strip()])
        df['Фото_превью'] = df['Фото'].apply(lambda x: x[0] if x else '')
        
        # Очищаем данные от NaN и конвертируем в список словарей
        df = df.dropna(subset=['Название', 'Фото_превью', 'Цена'])
        data = df.to_dict('records')
        
        return data
    except Exception as e:
        print(f"Ошибка при обработке файла: {e}")
        return None

# --- Маршруты для Администратора ---

@app.route('/admin/upload', methods=['GET', 'POST'])
def upload_file():
    
    # Простая проверка безопасности для POST-запроса
    if request.method == 'POST':
        if request.form.get('secret_key') != ADMIN_SECRET_KEY:
            return "Ошибка: Неверный секретный ключ администратора.", 403

        # Проверяем, был ли файл загружен
        if 'file' not in request.files:
            return redirect(request.url)
        file = request.files['file']
        
        # Если пользователь не выбрал файл
        if file.filename == '':
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            # Обрабатываем файл и обновляем каталог
            new_data = process_file(filepath)
            
            # Удаляем файл после обработки, независимо от успеха
            os.remove(filepath)
            
            if new_data is not None and len(new_data) > 0:
                save_catalog_data(new_data) # Сохраняем в файл
                return redirect(url_for('upload_success'))
            else:
                return "Ошибка при чтении или парсинге файла. Проверьте формат и наличие данных.", 400

    # GET-запрос: отображаем форму загрузки
    return render_template('upload_form.html', secret_key=ADMIN_SECRET_KEY)

@app.route('/admin/success')
def upload_success():
    return "Файл успешно загружен и каталог обновлен! <a href='/'>Перейти к каталогу</a>"

# --- Маршруты для Клиента ---

@app.route('/')
def catalog_page():
    """Главная страница каталога для клиентов."""
    return render_template('catalog.html')

@app.route('/container/<int:container_id>')
def container_detail(container_id):
    """Страница детализации контейнера."""
    data = load_catalog_data()
    container = next((item for item in data if item.get('ID') == container_id), None)
    
    if container is None:
        return "Контейнер не найден", 404
    
    return render_template('container_detail.html', container=container)

@app.route('/api/container/<int:container_id>')
def api_container_detail(container_id):
    """API для получения данных одного контейнера."""
    data = load_catalog_data()
    container = next((item for item in data if item.get('ID') == container_id), None)
    
    if container is None:
        return jsonify({"error": "Контейнер не найден"}), 404
    
    return jsonify(container)

@app.route('/api/catalog')
def get_catalog_data():
    """API-эндпоинт для получения данных каталога."""
    data = load_catalog_data()
    return jsonify(data)

if __name__ == '__main__':
    # Для тестирования в песочнице
    app.run(host='0.0.0.0', port=5000)
