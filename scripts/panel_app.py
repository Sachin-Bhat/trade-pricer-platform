#!/usr/bin/env python
"""
Interactive panel app for quick EUR option pricing and scenario analysis.
"""

from __future__ import annotations

from dataclasses import asdict

import holoviews as hv
import pandas as pd
import panel as pn
import panel_material_ui as pmu
from bokeh.models import ColorBar

from trade_pricer_platform import (
    EuropeanOption,
    fetch_yahoo_history,
    generate_scenarios,
    price_and_greeks,
)

hv.extension("bokeh")
pn.extension(
    "tabulator",
    sizing_mode="stretch_width",
    design="materialdesign",
)


def layout_app() -> pn.Column:
    # Inputs
    ticker = pn.widgets.TextInput(name="Ticker (Yahoo)", value="EURUSD=X")
    spot = pn.widgets.FloatInput(name="Spot", value=1.10, step=0.01, start=0.01)
    strike = pn.widgets.FloatInput(name="Strike", value=1.09, step=0.01, start=0.01)
    maturity = pn.widgets.FloatInput(
        name="Maturity (years)", value=0.5, step=0.05, start=0.01
    )
    rate = pn.widgets.FloatInput(name="Rate (cont.)", value=0.01, step=0.0005)
    vol = pn.widgets.FloatInput(name="Volatility", value=0.20, step=0.005, start=0.001)
    div_yield = pn.widgets.FloatInput(
        name="Dividend/Foreign Yield", value=0.0, step=0.0005
    )
    notional = pn.widgets.FloatInput(
        name="Notional", value=1_000_000.0, step=100_000.0, start=0.0
    )
    opt_type = pn.widgets.RadioButtonGroup(
        name="Type", options=["call", "put"], button_type="primary", value="call"
    )
    # Shock controls
    spot_shock = pn.widgets.FloatSlider(
        name="Spot shock (%)",
        start=0.0,
        end=5.0,
        step=0.5,
        value=1.0,
        format="0.000%",
    )
    vol_shock = pn.widgets.FloatSlider(
        name="Vol shock (abs)",
        start=0.0,
        end=0.1,
        step=0.005,
        value=0.01,
        format="0.000",
    )
    rate_shock = pn.widgets.FloatSlider(
        name="Rate shock (abs)",
        start=0.0,
        end=0.01,
        step=0.0005,
        value=0.001,
        format="0.0000",
    )
    preset_spot_up = pn.widgets.Button(name="+1% spot", button_type="primary")
    preset_spot_dn = pn.widgets.Button(name="-1% spot", button_type="primary")
    preset_vol_up = pn.widgets.Button(name="+1 vol pt", button_type="primary")
    preset_vol_dn = pn.widgets.Button(name="-1 vol pt", button_type="primary")
    preset_rate_up = pn.widgets.Button(name="+5 bp", button_type="primary")
    preset_rate_dn = pn.widgets.Button(name="-5 bp", button_type="primary")
    preset_reset = pn.widgets.Button(name="Reset shocks", button_type="warning")

    def _attach_presets():
        @pn.depends(preset_spot_up.param.clicks, watch=True)
        def _spot_up(_=None):
            spot_shock.value = min(spot_shock.end, spot_shock.value + 1.0)

        @pn.depends(preset_spot_dn.param.clicks, watch=True)
        def _spot_dn(_=None):
            spot_shock.value = max(spot_shock.start, spot_shock.value - 1.0)

        @pn.depends(preset_vol_up.param.clicks, watch=True)
        def _vol_up(_=None):
            vol_shock.value = min(vol_shock.end, vol_shock.value + 0.01)

        @pn.depends(preset_vol_dn.param.clicks, watch=True)
        def _vol_dn(_=None):
            vol_shock.value = max(vol_shock.start, vol_shock.value - 0.01)

        @pn.depends(preset_rate_up.param.clicks, watch=True)
        def _rate_up(_=None):
            rate_shock.value = min(rate_shock.end, rate_shock.value + 0.0005)

        @pn.depends(preset_rate_dn.param.clicks, watch=True)
        def _rate_dn(_=None):
            rate_shock.value = max(rate_shock.start, rate_shock.value - 0.0005)

        @pn.depends(preset_reset.param.clicks, watch=True)
        def _reset(_=None):
            spot_shock.value = 1.0
            vol_shock.value = 0.01
            rate_shock.value = 0.001

    _attach_presets()

    page = pmu.Page(
        title="EUR Option Pricer — Spot/Vol/Rate Scenarios",
        theme_toggle=True,
        dark_theme=False,
    )

    # Snap theme changes for Tabulator/JSON without waiting on Python callbacks
    instant_theme_css = """
    body.pmu-dark .tabulator, body.pn-theme-dark .tabulator {
      background-color: #0f172a !important;
      color: #e2e8f0 !important;
      border-color: #1f2937 !important;
    }
    body.pmu-dark .tabulator-row .tabulator-cell, body.pn-theme-dark .tabulator-row .tabulator-cell {
      border-color: #1f2937 !important;
    }
    body.pmu-dark .tabulator .tabulator-header, body.pn-theme-dark .tabulator .tabulator-header {
      background-color: #0b1220 !important;
      color: #e2e8f0 !important;
    }
    body.pmu-light .tabulator, body.pn-theme-light .tabulator {
      background-color: #ffffff !important;
      color: #0f172a !important;
      border-color: #e5e7eb !important;
    }
    body.pmu-light .tabulator-row .tabulator-cell, body.pn-theme-light .tabulator-row .tabulator-cell {
      border-color: #e5e7eb !important;
    }
    body.pmu-light .tabulator .tabulator-header, body.pn-theme-light .tabulator .tabulator-header {
      background-color: #f8fafc !important;
      color: #0f172a !important;
    }
    body.pmu-dark pre, body.pn-theme-dark pre {
      background-color: #0f172a !important;
      color: #e2e8f0 !important;
      border: 1px solid #1f2937 !important;
    }
    body.pmu-light pre, body.pn-theme-light pre {
      background-color: #f8fafc !important;
      color: #0f172a !important;
      border: 1px solid #e5e7eb !important;
    }
    """
    page.stylesheets = list(page.stylesheets) + [instant_theme_css]

    def compute_metrics(option_type, s, k, t, r, sig, q, n, ds, dv, dr):
        base = EuropeanOption(
            option_type=option_type,
            spot=s * (1 + ds / 100.0),
            strike=k,
            maturity=t,
            rate=r + dr,
            volatility=sig + dv,
            dividend_yield=q,
            notional=n,
        )
        return asdict(price_and_greeks(base))

    def compute_grid(option_type, s, k, t, r, sig, q, n, ds, dv, dr):
        spot_bump = ds / 100.0
        vol_bump = dv
        rate_bump = dr
        grid = generate_scenarios(
            EuropeanOption(
                option_type=option_type,
                spot=s,
                strike=k,
                maturity=t,
                rate=r,
                volatility=sig,
                dividend_yield=q,
                notional=n,
            ),
            spot_shocks=(-spot_bump, 0.0, spot_bump),
            vol_shocks=(-vol_bump, 0.0, vol_bump),
            rate_shocks=(-rate_bump, 0.0, rate_bump),
        )
        df = pd.DataFrame(grid)
        df["spot_shock"] = df["spot_shock"].map(lambda x: f"{x:+.2%}")
        df["vol_shock"] = df["vol_shock"].map(lambda x: f"{x:+.2%}")
        df["rate_shock"] = df["rate_shock"].map(lambda x: f"{x:+.2%}")
        return df

    def _plot_hook(dark: bool):
        def _hook(plot, _element):
            fig = plot.state
            bg = "#0b1220" if dark else "white"
            grid = "#1f2937" if dark else "#e5e7eb"
            fig.background_fill_color = bg
            fig.border_fill_color = bg
            fig.outline_line_color = bg
            for gridline in list(fig.xgrid) + list(fig.ygrid):
                gridline.grid_line_color = grid
                gridline.grid_line_alpha = 0.25
            for ax in list(fig.xaxis) + list(fig.yaxis):
                ax.major_label_text_color = "#e5e7eb" if dark else "black"
                ax.axis_label_text_color = "#e5e7eb" if dark else "black"
            for cb in fig.select(type=ColorBar):
                cb.background_fill_color = bg
                cb.bar_line_color = bg
                cb.border_line_color = bg
                cb.title_text_color = "#e5e7eb" if dark else "black"
                cb.major_label_text_color = "#e5e7eb" if dark else "black"

        return _hook

    def _hv_style(dark: bool) -> dict:
        bg = "#0b1220" if dark else "white"
        grid = "#1f2937" if dark else "#e5e7eb"
        return {
            "bgcolor": bg,
            "show_grid": True,
            "gridstyle": {"grid_line_color": grid, "grid_line_alpha": 0.25},
            "hooks": [_plot_hook(dark)],
        }

    def compute_heatmap(option_type, s, k, t, r, sig, q, n, dark):
        # Build a small spot x vol grid
        spots = [s * f for f in (0.95, 0.98, 1.0, 1.02, 1.05)]
        vols = [sig + bump for bump in (-0.05, -0.02, 0.0, 0.02, 0.05)]
        data = []
        for sp in spots:
            row = []
            for v in vols:
                params = EuropeanOption(
                    option_type=option_type,
                    spot=sp,
                    strike=k,
                    maturity=t,
                    rate=r,
                    volatility=max(float(v), 0.0001),
                    dividend_yield=q,
                    notional=n,
                )
                metrics = price_and_greeks(params)
                row.append(
                    {
                        "price": metrics.price,
                        "delta": metrics.delta,
                        "vega": metrics.vega,
                    }
                )
            data.append(row)
        df = pd.DataFrame(
            data, index=[f"{x:.3f}" for x in spots], columns=[f"{x:.2f}" for x in vols]
        )
        return df

    def heatmap_for_metric(metric: str):
        def _inner(df: pd.DataFrame, dark: bool):
            try:
                tidy = (
                    df.stack().apply(lambda m: m[metric]).rename(metric).reset_index()
                )
                tidy.columns = ["spot", "vol", metric]
                heatmap = hv.HeatMap(tidy).opts(
                    cmap="Viridis",
                    colorbar=True,
                    tools=["hover"],
                    height=320,
                    width=500,
                    invert_yaxis=True,
                    **_hv_style(dark),
                )
                return heatmap
            except Exception as exc:  # noqa: BLE001
                return pn.pane.Markdown(f"Heatmap unavailable: {exc}", width=500)

        return _inner

    def payoff_curve(option_type, s, k, n, r, sig, q, t, dark):
        xs = [s * f for f in (0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3)]
        payoffs = []
        priced = []
        bumped = []
        for x in xs:
            intrinsic = max(x - k, 0.0) if option_type == "call" else max(k - x, 0.0)
            payoffs.append(intrinsic * n)
            params = EuropeanOption(
                option_type=option_type,
                spot=x,
                strike=k,
                maturity=t,
                rate=r,
                volatility=sig,
                dividend_yield=q,
                notional=n,
            )
            params_bumped = EuropeanOption(
                option_type=option_type,
                spot=x,
                strike=k,
                maturity=t,
                rate=r + 0.0005,
                volatility=sig + 0.01,
                dividend_yield=q,
                notional=n,
            )
            priced.append(price_and_greeks(params).price)
            bumped.append(price_and_greeks(params_bumped).price)
        curves = hv.Overlay(
            [
                hv.Curve((xs, payoffs), label="Payoff"),
                hv.Curve((xs, priced), label="Today"),
                hv.Curve((xs, bumped), label="Vol+1pt, Rate+5bp"),
            ]
        ).opts(
            tools=["hover"],
            title="Payoff vs Current Value",
            legend_position="top_left",
            width=520,
            height=300,
            **_hv_style(dark),
        )
        return curves

    def smile(option_type, s, k, t, r, sig, q, n, dark):
        strikes = [k * f for f in (0.9, 0.95, 1.0, 1.05, 1.1)]
        vols = [sig + bump for bump in (-0.05, -0.02, 0.0, 0.02, 0.05)]
        points = []
        for strike_val, vol_val in zip(strikes, vols):
            params = EuropeanOption(
                option_type=option_type,
                spot=s,
                strike=strike_val,
                maturity=t,
                rate=r,
                volatility=max(float(vol_val), 0.0001),
                dividend_yield=q,
                notional=n,
            )
            px = price_and_greeks(params)
            mny = strike_val / s
            points.append((mny, vol_val, px.price))
        smile_curve = hv.Curve(
            [(p[0], p[1]) for p in points], "moneyness", "implied vol"
        ).opts(
            tools=["hover"],
            title="Synthetic Smile",
            **_hv_style(dark),
        )
        premium = hv.Scatter([(p[0], p[2]) for p in points], "moneyness", "price").opts(
            tools=["hover"],
            color="firebrick",
            title="Price vs Moneyness",
            **_hv_style(dark),
        )
        return pn.Column(
            pn.pane.HoloViews(smile_curve, sizing_mode="stretch_width", height=260),
            pn.pane.HoloViews(premium, sizing_mode="stretch_width", height=260),
            sizing_mode="stretch_width",
        )

    metrics_panel = pn.bind(
        compute_metrics,
        opt_type,
        spot,
        strike,
        maturity,
        rate,
        vol,
        div_yield,
        notional,
        spot_shock,
        vol_shock,
        rate_shock,
    )

    grid_panel = pn.bind(
        compute_grid,
        opt_type,
        spot,
        strike,
        maturity,
        rate,
        vol,
        div_yield,
        notional,
        spot_shock,
        vol_shock,
        rate_shock,
    )

    heatmap_panel = pn.bind(
        compute_heatmap,
        opt_type,
        spot,
        strike,
        maturity,
        rate,
        vol,
        div_yield,
        notional,
        page.param.dark_theme,
    )

    metrics_table = pn.pane.JSON(
        metrics_panel, name="Price & Greeks", depth=2, theme="light", width=320
    )
    grid_table = pn.widgets.Tabulator(
        grid_panel,
        pagination="remote",
        page_size=9,
        sizing_mode="fixed",
        width=1300,
        height=300,
    )

    card_classes = []

    controls = pn.Card(
        opt_type,
        spot,
        strike,
        maturity,
        rate,
        vol,
        div_yield,
        notional,
        title="Inputs",
        collapsible=False,
        sizing_mode="stretch_width",
        css_classes=card_classes,
    )
    shocks = pn.Card(
        pn.Row(
            preset_spot_dn,
            preset_spot_up,
            preset_vol_dn,
            preset_vol_up,
            preset_rate_dn,
            preset_rate_up,
            preset_reset,
            sizing_mode="stretch_width",
        ),
        spot_shock,
        vol_shock,
        rate_shock,
        title="Scenarios",
        collapsible=False,
        sizing_mode="stretch_width",
        css_classes=card_classes,
    )

    heatmap_tabs = pn.Tabs(
        (
            "Price heatmap",
            pn.panel(
                pn.bind(
                    heatmap_for_metric("price"), heatmap_panel, page.param.dark_theme
                ),
                sizing_mode="stretch_width",
            ),
        ),
        (
            "Delta heatmap",
            pn.panel(
                pn.bind(
                    heatmap_for_metric("delta"), heatmap_panel, page.param.dark_theme
                ),
                sizing_mode="stretch_width",
            ),
        ),
        (
            "Vega heatmap",
            pn.panel(
                pn.bind(
                    heatmap_for_metric("vega"), heatmap_panel, page.param.dark_theme
                ),
                sizing_mode="stretch_width",
            ),
        ),
        sizing_mode="stretch_width",
    )

    payoff = pn.bind(
        payoff_curve,
        opt_type,
        spot,
        strike,
        notional,
        rate,
        vol,
        div_yield,
        maturity,
        page.param.dark_theme,
    )
    smile_panel = pn.bind(
        smile,
        opt_type,
        spot,
        strike,
        maturity,
        rate,
        vol,
        div_yield,
        notional,
        page.param.dark_theme,
    )

    def term_structures(sig, r, dark):
        tenors = [0.25, 0.5, 1.0, 2.0, 5.0]
        vols = [max(sig + 0.01 * (i - 2), 0.0001) for i in range(len(tenors))]
        rates = [r + 0.0005 * i for i in range(len(tenors))]
        vol_curve = hv.Curve((tenors, vols), "tenor", "vol").opts(
            color="navy",
            tools=["hover"],
            title="Synthetic Vol Term",
            width=360,
            **_hv_style(dark),
        )
        rate_curve = hv.Curve((tenors, rates), "tenor", "rate").opts(
            color="darkgreen",
            tools=["hover"],
            title="Synthetic Rate Term",
            width=360,
            **_hv_style(dark),
        )
        return pn.Row(
            pn.pane.HoloViews(vol_curve, sizing_mode="stretch_width"),
            pn.pane.HoloViews(rate_curve, sizing_mode="stretch_width"),
            sizing_mode="stretch_width",
        )

    term_panel = pn.bind(term_structures, vol, rate, page.param.dark_theme)

    def risk_ladders(opt_type, s, k, t, r, sig, q, n, dark):
        shocks = [-0.05, -0.02, 0.0, 0.02, 0.05]
        records = generate_scenarios(
            EuropeanOption(
                option_type=opt_type,
                spot=s,
                strike=k,
                maturity=t,
                rate=r,
                volatility=sig,
                dividend_yield=q,
                notional=n,
            ),
            spot_shocks=shocks,
            vol_shocks=(0.0,),
            rate_shocks=(0.0,),
        )
        df = pd.DataFrame(records)
        df["spot_bucket"] = (df["spot_shock"] * 100).round(1)
        agg = df.groupby("spot_bucket")[["delta", "vega", "rho"]].sum().reset_index()
        bars_delta = hv.Bars(agg, "spot_bucket", "delta").opts(
            color="steelblue",
            title="Delta ladder (%)",
            tools=["hover"],
            width=360,
            height=260,
            **_hv_style(dark),
        )
        bars_vega = hv.Bars(agg, "spot_bucket", "vega").opts(
            color="orange",
            title="Vega ladder (%)",
            tools=["hover"],
            width=360,
            height=260,
            **_hv_style(dark),
        )
        bars_rho = hv.Bars(agg, "spot_bucket", "rho").opts(
            color="green",
            title="Rho ladder (%)",
            tools=["hover"],
            width=360,
            height=260,
            **_hv_style(dark),
        )
        return pn.Row(
            pn.pane.HoloViews(bars_delta, sizing_mode="stretch_width", height=260),
            pn.pane.HoloViews(bars_vega, sizing_mode="stretch_width", height=260),
            pn.pane.HoloViews(bars_rho, sizing_mode="stretch_width", height=260),
            sizing_mode="stretch_width",
        )

    ladders_panel = pn.bind(
        risk_ladders,
        opt_type,
        spot,
        strike,
        maturity,
        rate,
        vol,
        div_yield,
        notional,
        page.param.dark_theme,
    )

    def history_chart(tick, dark):
        try:
            hist = fetch_yahoo_history(tick)
        except Exception as exc:  # noqa: BLE001
            return pn.pane.Markdown(f"History unavailable: {exc}")
        if not hist:
            return pn.pane.Markdown("No history data.")
        dates, closes = zip(*hist)
        curve = hv.Curve((dates, closes), "date", "close").opts(
            tools=["hover"],
            title=f"History: {tick}",
            height=250,
            width=700,
            **_hv_style(dark),
        )
        return pn.pane.HoloViews(curve, sizing_mode="stretch_width")

    history_panel = pn.bind(history_chart, ticker, page.param.dark_theme)

    visuals_tabs = pn.Tabs(
        (
            "Payoff & Smile",
            pn.Row(
                pn.pane.HoloViews(payoff, sizing_mode="stretch_width"),
                smile_panel,
                sizing_mode="stretch_width",
            ),
        ),
        ("Term structure", term_panel),
        ("Risk ladders", ladders_panel),
        ("History", history_panel),
        sizing_mode="stretch_width",
    )

    main_layout = pn.Column(
        pn.pane.Markdown(
            "## EUR Option Pricer — Spot/Vol/Rate Scenarios\nSmall shocks cached client-side for fast response. FRED/Yahoo pulls cached in-process."
        ),
        pn.Row(controls, pn.Column(shocks, grid_table), sizing_mode="stretch_width"),
        pn.Row(
            metrics_table,
            sizing_mode="stretch_width",
        ),
        heatmap_tabs,
        visuals_tabs,
        sizing_mode="stretch_width",
    )

    def apply_theme(dark: bool) -> None:
        hv.renderer("bokeh").theme = pn.theme.DarkTheme.bokeh_theme if dark else None

    page.main[:] = [main_layout]
    page.param.watch(lambda event: apply_theme(event.new), "dark_theme")
    pn.state.onload(lambda: apply_theme(page.dark_theme))

    return page


def main() -> None:
    app = layout_app()
    app.servable("EUR Option Pricer")


# When served via `panel serve`, Panel executes the module and renders any servable objects.
layout_app().servable("EUR Option Pricer")

if __name__ == "__main__":
    main()
