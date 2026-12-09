from atexit import register
from flask import Flask, render_template, request, redirect, url_for
from banco import Banco
import relogio
from relatorio import Relatorio


app = Flask(__name__)

# O banco é criado e os JSON são lidos ao iniciar a aplicação.
banco = Banco()
banco.carregar()

# Ao encerrar normalmente o processo Python, os objetos são salvos nos JSON.
register(banco.salvar)  # sem () referência do método, para que ele seja executado depois, e não imediatamente.


@app.route("/")
def inicio():
    contas = banco.contas
    saldo_total = sum(conta.saldo for conta in contas)
    contas_correntes = sum(1 for conta in contas if conta.tipo == "corrente")
    contas_poupanca = sum(1 for conta in contas if conta.tipo == "poupanca")

    conta_maior_saldo = max(contas, key=lambda conta: conta.saldo) if contas else None
    conta_menor_saldo = min(contas, key=lambda conta: conta.saldo) if contas else None

    return render_template(
        "index.html",
        total_clientes=len(banco.clientes),
        total_contas=len(contas),
        total_agencias=1,
        saldo_total=saldo_total,
        contas_correntes=contas_correntes,
        contas_poupanca=contas_poupanca,
        conta_maior_saldo=conta_maior_saldo,
        conta_menor_saldo=conta_menor_saldo,
    )


@app.route("/clientes")
def pagina_clientes():
    clientes = banco.clientes if request.args.get("listar") == "1" else []
    return render_template("clientes.html", clientes=clientes)


@app.route("/contas")
def pagina_contas():
    contas = banco.contas if request.args.get("listar") == "1" else []
    return render_template("contas.html", clientes=banco.clientes, contas=contas, todas_contas=banco.contas)


@app.route("/agencias")
def pagina_agencias():
    # A agência mantém sua própria lista de contas associadas.
    return render_template("agencias.html", agencia=banco.agencia)


@app.route("/relatorios")
def pagina_relatorios():
    cliente = banco.buscar_cliente(request.args.get("cpf", ""))
    graficos, tendencia = [], None
    if cliente is not None:
        relatorio = Relatorio(cliente)
        tendencia, fig_tendencia = relatorio.analisar_tendencia()
        figuras = [relatorio.grafico_pizza(), relatorio.grafico_barras(),
                   relatorio.grafico_linhas(), fig_tendencia]
        # O plotly.js é carregado uma única vez (CDN), no primeiro gráfico.
        for figura in (f for f in figuras if f is not None):
            graficos.append(figura.to_html(full_html=False,
                                           include_plotlyjs="cdn" if not graficos else False))
    return render_template("relatorios.html", clientes=banco.clientes, cliente=cliente,
                           graficos=graficos, tendencia=tendencia,
                           data_simulada=relogio.hoje())


@app.route("/simular-mes", methods=["POST"])
def simular_mes():
    banco.simular_mes()
    return redirect(url_for("pagina_relatorios", cpf=request.form.get("cpf", "")))


@app.route("/cadastrar-cliente", methods=["POST"])
def cadastrar_cliente_pagina():
    nome = request.form.get("nome", "").strip()
    cpf = request.form.get("cpf", "").strip()
    tipo = request.form.get("tipo", "")

    if not nome or not cpf:
        return redirect(url_for("pagina_clientes", erro="dados"))

    cliente = banco.buscar_cliente(cpf)
    if cliente is not None:
        if cliente.nome.strip().lower() != nome.lower():
            return redirect(url_for("pagina_clientes", erro="nome"))
    else:
        cliente = banco.cadastrar_cliente(nome, cpf)

    conta = banco.criar_conta(cliente, tipo, 0)
    if conta is None:
        return redirect(url_for("pagina_clientes", erro="tipo"))

    banco.salvar()
    return redirect(url_for("pagina_clientes", sucesso="cadastro"))


@app.route("/criar-conta", methods=["POST"])
def criar_conta_pagina():
    cpf = request.form.get("cpf", "")
    tipo = request.form.get("tipo", "")

    try:
        saldo_inicial = float(request.form.get("saldo_inicial", "0"))
    except ValueError:
        return redirect(url_for("pagina_contas", erro="saldo"))

    cliente = banco.buscar_cliente(cpf)
    if cliente is None:
        return redirect(url_for("pagina_contas", erro="cliente"))
    if saldo_inicial < 0:
        return redirect(url_for("pagina_contas", erro="saldo"))

    conta = banco.criar_conta(cliente, tipo, saldo_inicial)
    if conta is None:
        return redirect(url_for("pagina_contas", erro="tipo"))

    banco.salvar()
    return redirect(url_for("pagina_contas", sucesso="conta"))


@app.route("/depositar", methods=["POST"])
def realizar_deposito():
    numero = request.form.get("numero_conta", "")
    try:
        valor = float(request.form.get("valor", "0"))
    except ValueError:
        valor = 0

    conta = banco.buscar_conta(numero)
    if conta is not None and conta.depositar(valor):
        banco.salvar()

    return redirect(url_for("pagina_contas", listar=1))


@app.route("/sacar", methods=["POST"])
def realizar_saque():
    numero = request.form.get("numero_conta", "")
    try:
        valor = float(request.form.get("valor", "0"))
    except ValueError:
        valor = 0

    conta = banco.buscar_conta(numero)
    if conta is not None and conta.sacar(valor):
        banco.salvar()

    return redirect(url_for("pagina_contas", listar=1))


@app.route("/transferir", methods=["POST"])
def realizar_transferencia():
    numero_origem = request.form.get("numero_origem", "")
    numero_destino = request.form.get("numero_destino", "")

    try:
        valor = float(request.form.get("valor", "0"))
    except ValueError:
        valor = 0

    origem = banco.buscar_conta(numero_origem)
    destino = banco.buscar_conta(numero_destino)

    # O método transferir valida saldo, valor e se as contas são diferentes.
    if origem is None or destino is None:
        resultado = "conta"
    elif not origem.transferir(destino, valor):
        resultado = "saldo"
    else:
        resultado = "transferencia"
        banco.salvar()

    return redirect(url_for("pagina_contas", listar=1, resultado=resultado))


@app.route("/excluir-conta", methods=["POST"])
def excluir_conta_pagina():
    numero = request.form.get("numero_conta", "")
    removida = banco.remover_conta(numero)
    if removida:
        banco.salvar()

    resultado = "excluida" if removida else "nao-encontrada"
    return redirect(url_for("pagina_contas", listar=1, resultado=resultado))


@app.route("/excluir-cliente", methods=["POST"])
def excluir_cliente_pagina():
    cpf = request.form.get("cpf", "")
    removido = banco.remover_cliente(cpf)
    if removido:
        banco.salvar()

    resultado = "cliente-excluido" if removido else "nao-encontrado"
    return redirect(url_for("pagina_clientes", listar=1, resultado=resultado))


if __name__ == "__main__":
    # Desativamos o reloader para não iniciar/carregar o banco duas vezes no debug.
    app.run(debug=True, use_reloader=False)
