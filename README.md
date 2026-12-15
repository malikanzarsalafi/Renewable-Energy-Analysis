
# Data Engineering Project

## Renewable Energy and Electricity Analysis

A distributed data engineering project using Python,
Playwright, Apache Hadoop, HDFS, Docker, Tailscale
and PostgreSQL.

## Team Members

- Anzar — Renewable energy projects and coordination
- Utkarsh — Renewable electricity generation
- Lucia — Electricity prices and markets
- Hitesh — Electricity consumption and demand

## Team members, scraped columns and database tables

### Anzar — Role A

**Scraped columns:**
- project_name
- country
- company
- capacity
- energy_type
- project_status
- images

**Assigned database tables:**
- `energy_projects`
- `countries`

### Utkarsh — Role B

**Scraped columns:**
- country
- date
- electricity_price
- currency
- market_information

**Assigned database tables:**
- `electricity_prices`
- `data_sources`

### Lucia — Role C

**Scraped columns:**
- country
- year
- energy_type
- installed_capacity
- electricity_generation
- renewable_percentage

**Assigned database tables:**
- `energy_generation`
- `energy_types`

### Hitesh — Role D

**Scraped columns:**
- country
- date
- electricity_consumption
- demand
- imports
- exports

**Assigned database tables:**
- `electricity_consumption`
- `media`

All eight tables will belong to one shared PostgreSQL database named `renewable_energy_db`.
## Project Workflow

1. Web crawling
2. Web scraping
3. Data cleaning and validation
4. Distributed storage using HDFS
5. Redundancy testing
6. PostgreSQL database integration
7. Business intelligence queries

## Repository Structure

Each team member maintains their own directory containing
crawler scripts, integration scripts and dependencies.

Collected datasets and media are stored in Hadoop HDFS.
