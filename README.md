# Electricity Meter Reading & Slab-wise Tariff Calculator

## Project Overview
The Electricity Meter Reading & Slab-wise Tariff Calculator is a Python-based desktop application developed using Tkinter and SQLite.

The application helps calculate electricity bills based on meter readings, connection types and slab-wise tariff rates. It also allows users to manage consumer details, update billing records and track payment status.

## Technologies Used
- **Python** – Main programming language
- **Tkinter** – Graphical User Interface (GUI)
- **SQLite** – Database management
- **ttk Treeview** – Displaying billing records

## Features
- Add and manage consumer details.
- Enter previous and current meter readings.
- Calculate electricity consumption automatically.
- Calculate bills using slab-wise tariff rates.
- Support Domestic, Commercial and Industrial connections.
- Save billing records in an SQLite database.
- Search consumer billing records.
- Update and delete existing bills.
- Mark bills as Paid or Unpaid.
- Validate user inputs and handle errors.

## Database Structure
The project uses two SQLite tables:

1. **consumers** – Stores consumer number, name, address, connection type and sanctioned load.
2. **meter_readings** – Stores reading month, previous reading, current reading, units consumed, bill amount, due date and payment status.

The tables are connected using a foreign key.

## How to Run the Project

### 1. Clone the Repository
```bash
git clone https://github.com/sanju722002/Electricity-Meter-Reading-Tariff-Calculator-.git
```

### 2. Open the Project Folder
```bash
cd Electricity-Meter-Reading-Tariff-Calculator-
```

### 3. Run the Python Application
```bash
python electricity_billing.py
```

Replace `electricity_billing.py` with your actual Python filename if it is different.

## Project Purpose
The main objective of this project is to simplify electricity bill calculation and consumer billing management through a user-friendly desktop application.

## Developed By
**Sanjay M**  
MCA Student

GitHub: [sanju722002](https://github.com/sanju722002)
