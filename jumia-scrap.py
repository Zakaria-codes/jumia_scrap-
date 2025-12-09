import requests
import os
import time
import random
import dotenv
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import mysql.connector
from mysql.connector import Error
from tqdm import tqdm

dotenv.load_dotenv()

db_config = {
    'host': os.getenv('DB_HOST'),
    'port': int(os.getenv('DB_PORT', 3306)),
    'user': os.getenv('DB_USER'),
    'password': os.getenv('DB_PASSWORD'),
    'database': os.getenv('DB_NAME'), 
}

base_url = 'https://www.jumia.ma/'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    'Accept-Language': 'fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7'
}

def get_db_connection():
    try:
        return mysql.connector.connect(**db_config)
    except Error as e:
        print(f"❌ Erreur de connexion DB: {e}")
        return None

def setup_database():
    conn = get_db_connection()
    if not conn: return
    
    try:
        cur = conn.cursor()
        queries = [
            """CREATE TABLE IF NOT EXISTS categories (
                id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(255), url TEXT)""",
            """CREATE TABLE IF NOT EXISTS subcategories (
                id INT AUTO_INCREMENT PRIMARY KEY, category_id INT, name VARCHAR(255), url TEXT,
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE)""",
            """CREATE TABLE IF NOT EXISTS subsubsubcategories (
                id INT AUTO_INCREMENT PRIMARY KEY, subcategory_id INT, name VARCHAR(255), url TEXT,
                FOREIGN KEY (subcategory_id) REFERENCES subcategories(id) ON DELETE CASCADE)""",
            """CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY, category_id INT, subcategory_id INT, subsubsubcat_id INT,
                subsubsubcat_url TEXT, name TEXT, price VARCHAR(255), discount VARCHAR(255), review VARCHAR(255),
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
                FOREIGN KEY (subcategory_id) REFERENCES subcategories(id) ON DELETE CASCADE,
                FOREIGN KEY (subsubsubcat_id) REFERENCES subsubsubcategories(id) ON DELETE CASCADE)"""
        ]
        for q in queries:
            cur.execute(q)
        conn.commit()
    except Error as e:
        print(e)
    finally:
        cur.close()
        conn.close()

def get_soup(url):
    try:
        time.sleep(random.uniform(0.5, 1.5))
        response = requests.get(url, headers=HEADERS, timeout=10)
        if response.status_code == 200:
            return BeautifulSoup(response.content, "lxml")
    except Exception:
        pass
    return None

def scrape_products(category_url, cat_id, subcat_id, subsubsub_id):
    products = []
    page_num = 1
    
    while page_num <= 5:
        url = f"{category_url}?page={page_num}"
        soup = get_soup(url)
        if not soup: break

        articles = soup.find_all("article", {'class': 'prd _fb col c-prd'})
        if not articles: break

        for article in articles:
            try:
                name_tag = article.find("h3", class_="name")
                name = name_tag.text.strip() if name_tag else "Inconnu"
                
                price_tag = article.find("div", class_="prc")
                price = price_tag.text.strip() if price_tag else "0"
                
                discount_tag = article.find("div", class_="bdg _dsct _sm")
                discount = discount_tag.text.strip() if discount_tag else "0%"
                
                review_tag = article.find("div", class_="stars _s")
                review = review_tag.text.strip() if review_tag else "0 avis"

                products.append((
                    cat_id, subcat_id, subsubsub_id, category_url,
                    name, price, discount, review
                ))
            except Exception:
                continue

        next_btn = soup.select_one("a[aria-label='Suivant']")
        if not next_btn or 'disabled' in next_btn.get('class', []):
            break
        
        page_num += 1
    
    return products

def extract_categories_structure():
    structure = []
    soup = get_soup(base_url)
    if not soup: return []

    flyout = soup.find("div", class_="flyout")
    if not flyout: return []
    
    main_cats = flyout.find_all("a", href=True)
    
    for cat in main_cats:
        cat_name = cat.get_text(strip=True)
        cat_url = urljoin(base_url, cat['href'])
        
        sub_soup = get_soup(cat_url)
        sub_list = []
        
        if sub_soup:
            card = sub_soup.select_one("div.card.-fh")
            if card:
                links = card.find_all("a", href=True)
                for sub in links[1:]: 
                    sub_name = sub.get_text(strip=True)
                    sub_url = urljoin(base_url, sub['href'])
                    sub_list.append({'name': sub_name, 'url': sub_url})
        
        structure.append({'name': cat_name, 'url': cat_url, 'subcategories': sub_list})
        
    return structure

def insert_data_optimized(data):
    conn = get_db_connection()
    if not conn: return
    
    try:
        cur = conn.cursor()
        cur.execute("SET FOREIGN_KEY_CHECKS=0")
        tables = ["products", "subsubsubcategories", "subcategories", "categories"]
        for t in tables: cur.execute(f"TRUNCATE TABLE {t}")
        cur.execute("SET FOREIGN_KEY_CHECKS=1")
        
        sql_cat = "INSERT INTO categories (name, url) VALUES (%s, %s)"
        sql_sub = "INSERT INTO subcategories (category_id, name, url) VALUES (%s, %s, %s)"
        sql_deep = "INSERT INTO subsubsubcategories (subcategory_id, name, url) VALUES (%s, %s, %s)"
        sql_prod = """INSERT INTO products 
                      (category_id, subcategory_id, subsubsubcat_id, subsubsubcat_url, name, price, discount, review) 
                      VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""

        for cat in data:
            cur.execute(sql_cat, (cat['name'], cat['url']))
            cat_id = cur.lastrowid
            
            for sub in cat['subcategories']:
                cur.execute(sql_sub, (cat_id, sub['name'], sub['url']))
                sub_id = cur.lastrowid
                
                cur.execute(sql_deep, (sub_id, "Default", sub['url']))
                deep_id = cur.lastrowid
                
                products = scrape_products(sub['url'], cat_id, sub_id, deep_id)
                
                if products:
                    cur.executemany(sql_prod, products)
                    conn.commit()

    except Error as e:
        print(e)
        conn.rollback()
    finally:
        cur.close()
        conn.close()

def main():
    setup_database()
    data = extract_categories_structure() 
    if data:
        insert_data_optimized(data)

if __name__ == "__main__":
    main()