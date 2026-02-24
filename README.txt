# GR Notebook House - Billing & Inventory System
## Installation Guide for Windows

---

### Requirements
- Windows 10 or 11
- Python 3.10 or higher ([Download here](https://www.python.org/downloads/))
- Internet connection (for first-time package download)

---

### Installation Steps

1. **Extract** this ZIP folder to any location (e.g., `C:\GR_Notebook_House\`)

2. **Install Python** if not already installed:
   - Go to https://www.python.org/downloads/
   - Download the latest Python 3.x installer
   - ⚠️ **Important:** During installation, check **"Add Python to PATH"**

3. **Run the installer:**
   - Double-click `setup.bat`
   - It will automatically:
     - Create a virtual environment
     - Install Flask and ReportLab
     - Set up the launcher

4. **Start the app anytime:**
   - Double-click `start_app.bat`
   - Open your browser and go to: **http://localhost:5000**

---

### Folder Structure

```
GR_Notebook_House/
│
├── setup.bat              ← Run once to install
├── start_app.bat          ← Run every time to start
├── README.txt             ← This file
│
└── app/                   ← Application files
    ├── app.py             ← Main Flask web app
    ├── database.py        ← Database logic
    ├── production.py      ← Production/BOM logic
    ├── invoice.py         ← PDF invoice generator
    ├── inventory.db       ← SQLite database
    ├── bom.json           ← Bill of Materials
    ├── default_products.json
    ├── default_materials.json
    ├── requirements.txt
    ├── templates/         ← HTML templates
    └── invoices/          ← Generated PDF invoices
```

---

### Features
- **Billing:** Create bills, generate PDF invoices
- **Products:** Manage product catalog and stock
- **Raw Materials:** Track raw material inventory and purchases
- **Production:** Log production runs with BOM-based material consumption
- **Expenses:** Track daily factory expenses
- **Reports:** View bills, production history, and daily summaries

---

### Troubleshooting

| Problem | Solution |
|---|---|
| `python` not recognized | Re-install Python and check "Add to PATH" |
| Port 5000 already in use | Close other apps using port 5000, or edit `app.py` to change the port |
| Packages fail to install | Check internet connection, then re-run `setup.bat` |
| Browser shows error | Wait 5 seconds after starting, then refresh |

---

### Backup
Your data is stored in `app/inventory.db`.  
Use the **Backup** button inside the app to create timestamped backups.

---

*GR Notebook House — Gangapur City*
