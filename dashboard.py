from datetime import date, datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

import config
import storage
from ssh_collector import CollectError, collect_calls_and_channels

st.set_page_config(page_title="Monitor SBC 160", layout="wide")

COLOR_CALLS = "#2a78d6"
COLOR_CHANNELS = "#eb6834"
SURFACE = "#fcfcfb"
GRID_COLOR = "#e1e0d9"
AXIS_COLOR = "#c3c2b7"
MUTED_COLOR = "#898781"

UNIT_TO_SECONDS = {"Segundos": 1, "Minutos": 60, "Horas": 3600}


def seconds_to_value_unit(seconds):
    if seconds >= 3600 and seconds % 3600 == 0:
        return seconds // 3600, "Horas"
    if seconds >= 60 and seconds % 60 == 0:
        return seconds // 60, "Minutos"
    return seconds, "Segundos"


def humanize_interval(seconds):
    value, unit = seconds_to_value_unit(seconds)
    return f"{value} {unit.lower()}"


def single_series_chart(df, column, color, title, x_domain):
    data = df[["timestamp", column]].rename(columns={column: "total"})
    axis_style = dict(gridColor=GRID_COLOR, domainColor=AXIS_COLOR, tickColor=AXIS_COLOR, labelColor=MUTED_COLOR)

    base = alt.Chart(data).encode(
        x=alt.X(
            "timestamp:T",
            title=None,
            scale=alt.Scale(domain=list(x_domain)),
            axis=alt.Axis(**axis_style),
        ),
        y=alt.Y("total:Q", title=None, axis=alt.Axis(**axis_style)),
    )
    area = base.mark_area(interpolate="monotone", color=color, opacity=0.1, line=False)
    line = base.mark_line(strokeWidth=2, interpolate="monotone", color=color)
    points = base.mark_circle(size=64, stroke=SURFACE, strokeWidth=2, color=color).encode(
        tooltip=[
            alt.Tooltip("timestamp:T", title="Quando", format="%d/%m %H:%M:%S"),
            alt.Tooltip("total:Q", title=title),
        ]
    )

    return (area + line + points).properties(title=title)


st.title("Monitor de Calls & Channels - SBC 160")

with st.sidebar:
    st.header("Janela do gráfico (ao vivo)")
    st.caption("O gráfico sempre mostra até agora e vai andando conforme chegam novas coletas.")
    col_wv, col_wu = st.columns([2, 1])
    window_value = col_wv.number_input("Mostrar últimos", min_value=1, value=1, step=1)
    window_unit = col_wu.selectbox("Unidade", list(UNIT_TO_SECONDS.keys()), index=2)
    window_seconds = window_value * UNIT_TO_SECONDS[window_unit]

    st.header("Filtro da tabela")
    today = date.today()
    start_date = st.date_input("Data inicial", value=today)
    end_date = st.date_input("Data final", value=today)
    if start_date > end_date:
        st.error("Data inicial não pode ser depois da data final.")
        st.stop()

    st.header("Busca automática (SSH no SBC)")
    cfg = config.load_config()
    st.caption(
        f"Intervalo atual: a cada {humanize_interval(cfg['interval_seconds'])}. "
        "A tela atualiza sozinha nesse mesmo ritmo, junto com cada busca."
    )

    default_value, default_unit = seconds_to_value_unit(cfg["interval_seconds"])
    col_value, col_unit = st.columns([2, 1])
    interval_value = col_value.number_input("Intervalo", min_value=1, value=default_value, step=1)
    interval_unit = col_unit.selectbox(
        "Unidade", list(UNIT_TO_SECONDS.keys()), index=list(UNIT_TO_SECONDS.keys()).index(default_unit)
    )
    if st.button("Salvar intervalo", width="stretch"):
        new_seconds = int(interval_value * UNIT_TO_SECONDS[interval_unit])
        config.save_interval_seconds(new_seconds)
        st.success(f"Intervalo salvo: a cada {humanize_interval(new_seconds)}.")

    if st.button("🔍 Buscar agora", width="stretch"):
        fresh_cfg = config.load_config()
        if not fresh_cfg["host"]:
            st.error("Configure o host do SBC no config.ini antes de buscar.")
        else:
            with st.spinner("Buscando no SBC..."):
                try:
                    calls, channels = collect_calls_and_channels(
                        host=fresh_cfg["host"],
                        port=fresh_cfg["port"],
                        user=fresh_cfg["user"],
                        password=fresh_cfg["password"],
                    )
                    storage.insert_snapshot(datetime.now(), calls, channels)
                    st.success(f"Coleta feita: {calls} calls, {channels} channels.")
                except CollectError as exc:
                    st.error(f"Falha na coleta: {exc}")
                except Exception as exc:
                    st.error(f"Erro inesperado: {exc}")

    # A tela relê o config.ini de novo aqui pra pegar o intervalo mais recente,
    # inclusive se ele acabou de ser alterado pelo botao "Salvar intervalo" acima.
    refresh_seconds = config.load_config()["interval_seconds"]


def live_section(start_date, end_date, window_seconds):
    latest = storage.get_latest_snapshot()

    col1, col2, col3 = st.columns(3)
    if latest is None:
        st.info("Nenhuma coleta registrada ainda.")
    else:
        col1.metric("Calls (última coleta)", latest["calls"])
        col2.metric("Channels (última coleta)", latest["channels"])
        col3.metric("Última coleta", f"{latest['date']} {latest['time']}")

    st.subheader("Histórico (ao vivo)")
    now = datetime.now()
    cutoff = now - timedelta(seconds=window_seconds)
    live_rows = storage.get_snapshots_since(cutoff.isoformat(timespec="seconds"))

    if not live_rows:
        st.info("Sem coletas na janela selecionada.")
    else:
        live_df = pd.DataFrame(live_rows)
        live_df["timestamp"] = pd.to_datetime(live_df["timestamp"])

        col_calls, col_channels = st.columns(2)
        with col_calls:
            st.altair_chart(
                single_series_chart(live_df, "calls", COLOR_CALLS, "Calls", (cutoff, now)), width="stretch"
            )
        with col_channels:
            st.altair_chart(
                single_series_chart(live_df, "channels", COLOR_CHANNELS, "Channels", (cutoff, now)), width="stretch"
            )

    st.subheader("Registros")
    table_rows = storage.get_snapshots(start_date.isoformat(), end_date.isoformat())
    if not table_rows:
        st.info("Sem registros no período selecionado.")
        return

    table_df = pd.DataFrame(table_rows).sort_values("timestamp", ascending=False)[
        ["date", "time", "calls", "channels"]
    ].rename(columns={"date": "Data", "time": "Hora", "calls": "Calls", "channels": "Channels"})
    st.dataframe(table_df, width="stretch", hide_index=True)


st_autorefresh(interval=refresh_seconds * 1000, key="auto_refresh")

live_section(start_date, end_date, window_seconds)
