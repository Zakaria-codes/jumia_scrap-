# 🛍️ Jumia Category Scraper (3 Levels)

This Python script scrapes **categories**, **subcategories**, and **sub-subcategories** from [Jumia.ma](https://www.jumia.ma/) and stores them in a MySQL database.

---

## 📦 Features

- Extracts 3 levels of categories:
  - Categories
  - Subcategories
  - Sub-subcategories
- Stores the data in MySQL (`jumia` database)
- Prevents duplicate entries
- No deletion of existing data
- Handles character encoding for Arabic & French content

---

## ⚙️ Requirements

- Python 3.7+
- MySQL Server running locally
- Internet access to load Jumia.ma

---

## 📁 Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
