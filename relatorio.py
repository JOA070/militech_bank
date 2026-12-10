import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import statsmodels.api as sm
import relogio


class Relatorio:
    """Gera gráficos e análise de tendência a partir dos objetos de um Cliente."""

    def __init__(self, cliente):
        self.cliente = cliente

    # ------------------------------------------------------------------
    # Preparação dos dados (objetos -> DataFrame do pandas)
    # ------------------------------------------------------------------
    def _rotulo(self, conta):
        return f"{conta.tipo.title()} {conta.numero_conta}"

    def dataframe_transacoes(self):
        linhas = []
        for conta in self.cliente.contas:
            for t in conta.transacoes:
                linhas.append({
                    "Conta": self._rotulo(conta),
                    "Tipo": t.tipo,
                    "Data": pd.Timestamp(t.data),
                    "Valor": t.valor,
                    "Movimento": t.valor_assinado,
                    "Saldo": t.saldo_apos,
                    "Direção": "Entradas" if t.eh_entrada else "Saídas",
                })
        df = pd.DataFrame(linhas, columns=["Conta", "Tipo", "Data", "Valor",
                                           "Movimento", "Saldo", "Direção"])
        return df.sort_values("Data", kind="stable").reset_index(drop=True)

    def serie_saldo_diario(self):
        """Saldo total do cliente ao final de cada dia com movimentação."""
        df = self.dataframe_transacoes()
        if df.empty:
            return pd.DataFrame(columns=["Data", "Saldo"])
        df["Saldo Total"] = df["Movimento"].cumsum()
        df["Dia"] = df["Data"].dt.normalize()
        diario = df.groupby("Dia")["Saldo Total"].last().reset_index()
        diario = diario.rename(columns={"Dia": "Data", "Saldo Total": "Saldo"})

        # Inclui os meses simulados e o dia de hoje: se não houve movimentação
        # nessas datas, o saldo simplesmente se manteve (calculado "até aquela data").
        primeira = df["Data"].min().normalize()
        extras = []
        for d in relogio.marcos() + [relogio.hoje()]:
            ts = pd.Timestamp(d)
            if ts > primeira and ts not in set(diario["Data"]) and ts not in extras:
                saldo = df.loc[df["Data"] < ts + pd.Timedelta(days=1), "Movimento"].sum()
                extras.append(ts)
                diario.loc[len(diario)] = [ts, saldo]
        diario = diario.sort_values("Data").reset_index(drop=True)
        return diario

    # ------------------------------------------------------------------
    # 1. Gráfico de pizza: patrimônio por conta
    # ------------------------------------------------------------------
    def grafico_pizza(self):
        contas = self.cliente.contas
        if not contas or sum(c.saldo for c in contas) <= 0:
            return None
        df = pd.DataFrame({
            "Conta": [self._rotulo(c) for c in contas],
            "Saldo": [c.saldo for c in contas],
        })
        return px.pie(df, values="Saldo", names="Conta", hole=0.3,
                      title=f"Distribuição de Patrimônio - {self.cliente.nome}")

    # ------------------------------------------------------------------
    # 2. Gráfico de barras: entradas x saídas por mês
    # ------------------------------------------------------------------
    def grafico_barras(self):
        df = self.dataframe_transacoes()
        if df.empty:
            return None
        df["Mês"] = df["Data"].dt.strftime("%Y-%m")
        agrupado = df.groupby(["Mês", "Direção"], as_index=False)["Valor"].sum()
        return px.bar(agrupado, x="Mês", y="Valor", color="Direção", barmode="group",
                      title="Movimentação Financeira Mensal",
                      labels={"Valor": "Valor (R$)"},
                      color_discrete_map={"Entradas": "green", "Saídas": "red"})

    # ------------------------------------------------------------------
    # 3. Gráfico de linhas: evolução do saldo
    # ------------------------------------------------------------------
    def grafico_linhas(self):
        df = self.dataframe_transacoes()
        if df.empty:
            return None
        fig = px.line(df, x="Data", y="Saldo", color="Conta", markers=True,
                      title="Evolução do Saldo ao Longo do Tempo")
        total = self.serie_saldo_diario()
        fig.add_trace(go.Scatter(x=total["Data"], y=total["Saldo"], mode="lines+markers",
                                 name="Total do cliente", line=dict(color="black", dash="dot")))
        fig.update_layout(xaxis_title="Período", yaxis_title="Saldo (R$)")
        return fig

    # ------------------------------------------------------------------
    # 4. Regressão linear: tendência do saldo total
    # ------------------------------------------------------------------
    def analisar_tendencia(self, dias_previsao=30):
        """Ajusta saldo = a + b * dias (OLS). Retorna (resultado, figura)."""
        serie = self.serie_saldo_diario()
        if len(serie) < 3:
            return None, None  # poucos dias distintos para uma regressão confiável

        x = (serie["Data"] - serie["Data"].min()).dt.days.astype(float)
        y = serie["Saldo"].astype(float)

        modelo = sm.OLS(y, sm.add_constant(x)).fit()
        intercepto, inclinacao = float(modelo.params.iloc[0]), float(modelo.params.iloc[1])

        # Previsão para os próximos dias.
        x_ultimo = float(x.max())
        x_futuro = pd.Series([x_ultimo, x_ultimo + dias_previsao])
        y_futuro = modelo.predict(sm.add_constant(x_futuro, has_constant="add"))
        previsao = float(y_futuro.iloc[-1])

        if inclinacao > 0:
            sentido = "crescimento"
        elif inclinacao < 0:
            sentido = "queda"
        else:
            sentido = "estabilidade"

        resultado = {
            "inclinacao_por_dia": inclinacao,
            "intercepto": intercepto,
            "r2": float(modelo.rsquared),
            "p_valor": float(modelo.pvalues.iloc[1]),
            "previsao": previsao,
            "dias_previsao": dias_previsao,
            "tendencia": sentido,
        }

        data_inicio = serie["Data"].min()
        data_fim = serie["Data"].max()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=serie["Data"], y=y, mode="markers", name="Saldo observado"))
        fig.add_trace(go.Scatter(x=serie["Data"], y=modelo.fittedvalues, mode="lines",
                                 name="Regressão linear", line=dict(color="red")))
        fig.add_trace(go.Scatter(
            x=[data_fim, data_fim + pd.Timedelta(days=dias_previsao)], y=y_futuro,
            mode="lines", name=f"Projeção ({dias_previsao} dias)", line=dict(color="red", dash="dash")))
        fig.update_layout(title=f"Tendência do Saldo - {self.cliente.nome}",
                          xaxis_title="Data", yaxis_title="Saldo total (R$)")
        return resultado, fig
