import geopandas as gpd
import pandas as pd
from bokeh.io import curdoc
from bokeh.models import GeoJSONDataSource, LinearColorMapper, ColorBar, Select, Slider
from bokeh.plotting import figure
from bokeh.layouts import column
from bokeh.palettes import OrRd
from datetime import datetime

# --- Load shapefile ---
de_states = gpd.read_file(r'de_state.shp')

# --- Load CSV ---
covid = pd.read_csv('covid_de.csv')
covid['date'] = pd.to_datetime(covid['date'])  # convert date column

# --- Clean names if needed ---
covid_state = covid.groupby('state', as_index=False)['cases'].sum()
covid_state.rename(columns={'state': 'GEN'}, inplace=True)
covid_state = covid_state.replace({
    'Baden-Wuerttemberg': 'Baden-Württemberg',
    'Thueringen': 'Thüringen'
})

# --- Merge shapefile + covid data ---
merged = de_states.merge(covid_state, on='GEN', how='left')
merged['cases'] = merged['cases'].fillna(0)

# --- Ensure age/gender columns are strings ---
covid['age_group'] = covid['age_group'].astype(str)
covid['gender'] = covid['gender'].astype(str)

# --- Function to aggregate data by age, gender, date ---
def get_agg_data(age='all', gender='all', date_filter=None):
    df = covid.copy()
    if age != 'all':
        df = df[df['age_group'] == age]
    if gender != 'all':
        df = df[df['gender'] == gender]
    if date_filter is not None:
        df = df[df['date'] <= date_filter]
    merged_new = merged.copy()
    merged_new['cases'] = merged_new['GEN'].map(df.groupby('state')['cases'].sum())
    merged_new['cases'] = merged_new['cases'].fillna(0)
    return GeoJSONDataSource(geojson=merged_new.to_json())

# --- Initial data source ---
geo_source = get_agg_data()

# --- Color mapper ---
mapper = LinearColorMapper(
    palette=list(reversed(OrRd[6])),
    low=merged['cases'].min(),        # dynamically use current min
    high=merged['cases'].max()        # dynamically use current max
)

# --- Create figure ---
p = figure(title="COVID-19 Cases by State in Germany",
           x_axis_location=None, y_axis_location=None,
           tooltips=[("State", "@GEN"), ("Cases", "@cases")])
p.grid.visible = False

# --- Add patches (states) ---
p.patches('xs', 'ys', source=geo_source,
          fill_color={'field': 'cases', 'transform': mapper},
          line_color='black', line_width=0.25)

# --- Add color bar ---
color_bar = ColorBar(color_mapper=mapper, label_standoff=12, width=8, location=(0, 0))
p.add_layout(color_bar, 'right')

# --- Dropdowns ---
age_options = ["all"] + sorted(covid['age_group'].dropna().unique().tolist())
gender_options = ["all"] + sorted(covid['gender'].dropna().unique().tolist())

age_select = Select(title="Age Group:", value="all", options=age_options)
gender_select = Select(title="Gender:", value="all", options=gender_options)

# --- Time slider ---
from bokeh.models import Slider
from datetime import datetime, timedelta

# Ensure 'date' column is datetime
covid['date'] = pd.to_datetime(covid['date'])

# --- Prepare slider values ---
min_date = covid['date'].min()
max_date = covid['date'].max()

# Slider will use ordinal integers representing each date
date_range = pd.date_range(min_date, max_date, freq='D')
date_to_index = {d: i for i, d in enumerate(date_range)}
index_to_date = {i: d for i, d in enumerate(date_range)}

date_slider = Slider(
    start=0,
    end=len(date_range) - 1,
    value=len(date_range) - 1,
    step=1,
    title=f"Date: {max_date.strftime('%Y-%m-%d')}"
)

# --- Callback function ---
def update(attr, old, new):
    selected_date = index_to_date[date_slider.value]
    date_slider.title = f"Date: {selected_date.strftime('%Y-%m-%d')}"

    # Filter covid data based on dropdowns and slider
    df = covid.copy()
    if age_select.value != 'all':
        df = df[df['age_group'] == age_select.value]
    if gender_select.value != 'all':
        df = df[df['gender'] == gender_select.value]
    df = df[df['date'] <= selected_date]

    # Aggregate by state
    merged_new = merged.copy()
    merged_new['cases'] = merged_new['GEN'].map(df.groupby('state')['cases'].sum())
    merged_new['cases'] = merged_new['cases'].fillna(0)

    # Update the GeoJSON source
    geo_source.geojson = GeoJSONDataSource(geojson=merged_new.to_json()).geojson

# Link callbacks
date_slider.on_change('value', update)
age_select.on_change('value', update)
gender_select.on_change('value', update)

# --- Layout ---
layout = column(age_select, gender_select, date_slider, p)
curdoc().add_root(layout)
curdoc().title = "COVID Dashboard"
