# motorcoach-dashboard
Dashboard repository for the "Las Vegas Motorcoach Resort Rental Data Analysis &amp; Website Enhancement" project in the JoAnn Patrick-Ezzell ’75 &amp; Andrew Ezzell Data Science Student Fellows Program.

## How to Run
 
1. Install the required packages:
   ```
   pip install streamlit pandas plotly us country_converter holidays
   ```
2. From the project root folder, start the dashboard:
   ```
   streamlit run app.py
   ```
3. If the dashboard still shows old data after a data file changes, press **C** in the browser and choose **Clear caches**.

## Project Structure
 
| Path | Purpose |
|---|---|
| `app.py` | Entry point. Sets the page style and the sidebar navigation. |
| `data_loader.py` | Shared functions that load and prepare the data for every page (`load_data`, `load_bookings`, `load_calendar`). |
| `pages/introduction/` | Introduction pages: Project Overview, About the Data, Meet the Team. |
| `pages/introduction/profile_images/` | Team, stakeholder, and mentor photos for the Meet the Team page. |
| `pages/analytics/` | Chart pages: Guest Occupancy, Guest Arrivals, Guest Origins. |
| `motorcoachdata_new.csv` | Cleaned 2025 booking data. Main dataset for the dashboard. |
| `data/bookings.csv` | Earlier booking export, still read by `load_bookings()` for some figures. |
| `calendar_2025.csv` | 2025 calendar of U.S. and Canadian holidays, Las Vegas events, and resort events. |
| `make_calendar.py` | Script that creates `calendar_2025.csv`. Run it again only if the holidays or events change. |
| `booking_analytics.py` | Standalone analysis script. Not used by the dashboard. |
| `us_states/` | U.S. state boundary files (GeoJSON) for the North America maps. |
| `canadian_providences/` | Canadian province boundary file (GeoJSON) for the North America maps. |
| `.streamlit/config.toml` | Streamlit theme settings. |


## Data Dictionary

- **Source:** booking records provided by Las Vegas Motorcoach Resort (LVMR), cleaned by the project team into `motorcoachdata_new.csv`.
- **Coverage:** stays with a check-in date in calendar year 2025, realized bookings only (cancellations are not included). Some stays end in January 2026, and some bookings were made in 2023–2024.
- **Columns:** 14 original fields plus 9 date fields derived by the team (23 in total).
- **Date format:** `M/D/YYYY` (for example, `11/20/2025`).

### Original fields

| Column | Type | Description | Values / format |
|---|---|---|---|
| `booking_type` | category | Type of stay recorded for the lot | `owner`, `renter` |
| `property_code` | string | Identifier of the lot that was booked | e.g. `Site 123` |
| `start_date` | date | Check-in date | `YYYY-MM-DD` |
| `end_date` | date | Check-out date | `YYYY-MM-DD` |
| `trip_nights` | integer | Number of nights | 1–30 |
| `booking_source` | category | Channel through which the booking was made | `App`, `Website`, `Owner APP` |
| `booked_at` | datetime | When the booking was originally created | `YYYY-MM-DD HH:MM` |
| `admin_last_name` | string | Last name of the rental desk staff member who processed the booking | — |
| `admin_email` | string | Email of the rental desk staff member who processed the booking | — |
| `trip_confirmation_number` | string | Booking confirmation number | — |
| `guest_address_state` | string | Guest's state or province | e.g. `GA`, `UT` |
| `guest_address_country` | category | Guest's country | e.g. `US`, `CA` |
| `guest_address_postal_code` | string | Guest's ZIP or postal code | US and Canadian postal codes |
| `property_area_groups` | category | Lot tier | `Diamond`, `Gold`, `Silver`, `Bronze` |

### Derived fields
 
| Column | Type | Description | Values / format |
|---|---|---|---|
| `start_month` | category | Month of `start_date` | `January` – `December` |
| `start_day` | integer | Day of the month of `start_date` | 1–31 |
| `start_year` | integer | Year of `start_date` | `2025` |
| `end_month` | category | Month of `end_date` | `January` – `December` |
| `end_day` | integer | Day of the month of `end_date` | 1–31 |
| `end_year` | integer | Year of `end_date` | `2025`, `2026` |
| `booked_at_month` | category | Month of `booked_at` | `January` – `December` |
| `booked_at_day` | integer | Day of the month of `booked_at` | 1–31 |
| `booked_at_year` | integer | Year of `booked_at` | `2023`, `2024`, `2025` |

### Reference values

| Tier | Rental lots |
|---|---|
| Bronze | 35 |
| Silver | 48 |
| Gold | 50 |
| Diamond | 25 |
| **Total** | **158** |




