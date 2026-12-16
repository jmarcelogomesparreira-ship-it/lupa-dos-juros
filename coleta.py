"""
Comparador de Juros — coleta de dados do Banco Central (API Olinda + SGS).

Gera dados.json e dados.js (este é o que o index.html carrega).
Uso:  python coleta.py            (precisa de internet)
Roda sozinho todo dia pelo GitHub Actions (.github/workflows/atualizar.yml).
"""
import json
import time
import re
import statistics
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

OLINDA = "https://olinda.bcb.gov.br/olinda/servico/taxaJuros/versao/v2/odata"
SGS_SELIC = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial={ini}"  # meta Selic (% a.a.)
MESES_HISTORICO = 24

# Nome curto e amigável de cada modalidade
CURTOS = {
    "Aquisição de veículos - Prefixado": "Financiamento de veículo",
    "Aquisição de outros bens - Prefixado": "Financiamento de outros bens",
    "Arrendamento mercantil de veículos - Prefixado": "Leasing de veículo",
    "Cartão de crédito - rotativo total - Prefixado": "Cartão de crédito rotativo",
    "Cartão de crédito - parcelado - Prefixado": "Cartão de crédito parcelado",
    "Cheque especial - Prefixado": "Cheque especial",
    "Crédito pessoal consignado INSS - Prefixado": "Consignado INSS",
    "Crédito pessoal consignado privado - Prefixado": "Consignado CLT (privado)",
    "Crédito pessoal consignado público - Prefixado": "Consignado servidor público",
    "Crédito pessoal não consignado - Prefixado": "Crédito pessoal",
    "Desconto de cheques - Prefixado": "Desconto de cheques",
    "Desconto de duplicatas - Prefixado": "Desconto de duplicatas",
    "Antecipação de faturas de cartão de crédito - Prefixado": "Antecipação de recebíveis de cartão",
    "Capital de giro com prazo até 365 dias - Prefixado": "Capital de giro até 1 ano",
    "Capital de giro com prazo até 365 dias - Pós-fixado referenciado em juros flutuantes": "Capital de giro até 1 ano (pós)",
    "Capital de giro com prazo superior a 365 dias - Prefixado": "Capital de giro acima de 1 ano",
    "Capital de giro com prazo superior a 365 dias - Pós-fixado referenciado em juros flutuantes": "Capital de giro acima de 1 ano (pós)",
    "Conta garantida - Prefixado": "Conta garantida",
    "Conta garantida - Pós-fixado referenciado em juros flutuantes": "Conta garantida (pós)",
    "Vendor - Prefixado": "Vendor",
    "Adiantamento sobre contratos de câmbio (ACC) - Pós-fixado referenciado em moeda estrangeira": "ACC (câmbio)",
    "Financiamento imobiliário com taxas de mercado - Prefixado": "Imobiliário mercado (prefixado)",
    "Financiamento imobiliário com taxas de mercado - Pós-fixado referenciado em TR": "Imobiliário mercado (TR)",
    "Financiamento imobiliário com taxas de mercado - Pós-fixado referenciado em IPCA": "Imobiliário mercado (IPCA)",
    "Financiamento imobiliário com taxas reguladas - Prefixado": "Imobiliário regulado (prefixado)",
    "Financiamento imobiliário com taxas reguladas - Pós-fixado referenciado em TR": "Imobiliário regulado (TR)",
    "Financiamento imobiliário com taxas reguladas - Pós-fixado referenciado em IPCA": "Imobiliário regulado (IPCA)",
}

SIGLAS = {"S.A.", "S/A", "SA", "BV", "BRB", "BTG", "BMG", "XP", "C6", "CCB", "BNP", "ABC", "BS2", "CEF",
          "PAN", "BRDE", "BDMG", "BNB", "BANESE", "BANESTES", "BANRISUL", "MUFG", "JP", "ICBC", "CNH",
          "GM", "RCI", "PSA", "BMW", "CREDIT", "AG", "KDB", "UBS", "BOCOM", "BOFA", "HSBC", "DLL", "CSF",
          "FIDC", "LTDA", "LTDA.", "SCFI", "CFI", "II", "III"}


def get_json(url, tentativas=6):
    ultimo = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "comparador-juros/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # rede instável do BC (502/503/timeout): espera e tenta de novo
            ultimo = e
            if n < tentativas - 1:
                espera = min(10 * 2 ** n, 120)  # 10s, 20s, 40s, 80s, 120s
                print(f"   ⚠ {e} — nova tentativa em {espera}s ({n + 2}/{tentativas})", flush=True)
                time.sleep(espera)
    raise ultimo


def olinda(recurso, **params):
    params.setdefault("$format", "json")
    params.setdefault("$top", "100000")
    q = urllib.parse.urlencode(params, quote_via=urllib.parse.quote, safe="$'")
    return get_json(f"{OLINDA}/{recurso}?{q}")["value"]


MINUSC = {"do", "da", "de", "dos", "das", "e"}


def _palavra(p):
    if not p:
        return p
    if p.upper() in SIGLAS:
        return p.upper()
    low = p.lower()
    if low in MINUSC:
        return low
    if len(p) <= 3 and p.isalpha():
        return p.upper()
    if "." in p:  # J.P. / Est.
        return ".".join(_palavra(x) for x in p.split("."))
    if "-" in p:  # Mercedes-Benz
        return "-".join(_palavra(x) for x in p.split("-"))
    if p.startswith("("):
        return "(" + _palavra(p[1:])
    return p[:1].upper() + p[1:].lower()


def nome_banco(n):
    n = " " + n.strip().upper() + " "
    n = re.sub(r"\bBCO\b", "BANCO", n)
    n = re.sub(r"\bEST\.", "ESTADO", n)
    n = re.sub(r"\s-\s.*LIQUIDA.*$", " ", n)
    n = re.sub(r"(\s|-)(S\.\s?A\.?|S/A|S\sA)(?=\s|$|-)", " ", n)
    n = re.sub(r"\s-\s", " ", n)
    n = re.sub(r"\s+", " ", n).strip(" .-,")
    n = re.sub(r"\s(CFI|C\.F\.I|SCFI|S\.C\.F\.I)\.?$", "", n).strip(" .-,")
    out = " ".join(_palavra(p) for p in n.split())
    out = out[:1].upper() + out[1:]
    return AJUSTES.get(out, out)


AJUSTES = {
    "Banco. J.Safra": "Banco J. Safra", "Deutsche Bank S.A.Banco Alemao": "Deutsche Bank",
    "Will Financeira S.A.CFI": "Will Financeira", "Bbva Brasil BI": "BBVA Brasil",
    "Banco DES. de MG": "BDMG", "FIN. Itau CBD": "Financeira Itaú CBD", "BMW SA": "BMW Financeira",
    "Omni SA": "Omni Financeira", "Caixa Economica Federal": "Caixa Econômica Federal",
    "Banco da Amazonia": "Banco da Amazônia", "Banco Ribeirao Preto": "Banco Ribeirão Preto",
    "Banco Triangulo": "Banco Triângulo", "Parana Banco": "Paraná Banco", "NU Financeira": "Nu Financeira",
    "Banco do Estado do RS": "Banrisul", "Banco do Estado de SE": "Banese", "Banco do Estado do PA": "Banpará",
    "Itaú Unibanco Holding": "Itaú Unibanco (Holding)", "Banco LA Nacion Argentina": "Banco de la Nación Argentina",
    "Banco LA Provincia B Aires BCE": "Banco de la Provincia de Buenos Aires",
}


def main():
    print("1/5 Períodos disponíveis…")
    datas = olinda("ConsultaDatas")
    diarias = sorted([d for d in datas if d["tipoModalidade"] == "D"], key=lambda d: d["inicioPeriodo"])
    ultimo = diarias[-1]

    # uma janela por mês (a última que termina em cada mês) para o histórico
    por_mes = {}
    for d in diarias:
        por_mes[d["fimPeriodo"][:7]] = d
    meses = sorted(por_mes)[-MESES_HISTORICO:]
    janelas = [por_mes[m] for m in meses]
    if janelas[-1]["inicioPeriodo"] != ultimo["inicioPeriodo"]:
        janelas.append(ultimo)

    print(f"2/5 Taxas diárias em {len(janelas)} janelas (última: {ultimo['inicioPeriodo']} a {ultimo['fimPeriodo']})…")
    linhas = []  # (data_ref, segmento, modalidade, banco, cnpj8, mes, ano, posicao)
    for j in janelas:
        vals = olinda("TaxasJurosDiariaPorInicioPeriodo", **{"$filter": f"InicioPeriodo eq '{j['inicioPeriodo']}'"})
        for r in vals:
            linhas.append((j["fimPeriodo"], r["Segmento"], r["Modalidade"], r["InstituicaoFinanceira"], r["cnpj8"],
                           r["TaxaJurosAoMes"], r["TaxaJurosAoAno"], r["Posicao"]))
        print(f"   {j['inicioPeriodo']} → {len(vals)} taxas")

    print("3/5 Financiamento imobiliário (mensal)…")
    mensais = sorted({d["inicioPeriodo"][:7] for d in datas if d["tipoModalidade"] == "M"})[-MESES_HISTORICO:]
    vals = olinda("TaxasJurosMensalPorMes", **{"$filter": f"anoMes ge '{mensais[0]}'"})
    for r in vals:
        linhas.append((r["anoMes"] + "-28", "PESSOA FÍSICA", r["Modalidade"], r["InstituicaoFinanceira"], r["cnpj8"],
                       r["TaxaJurosAoMes"], r["TaxaJurosAoAno"], r["Posicao"]))
    print(f"   {len(vals)} taxas de {mensais[0]} a {mensais[-1]}")

    print("4/5 Selic…")
    selic = []
    try:
        ini = datetime.strptime(janelas[0]["inicioPeriodo"], "%Y-%m-%d").strftime("%d/%m/%Y")
        s = get_json(SGS_SELIC.format(ini=ini))
        selic = [[datetime.strptime(x["data"], "%d/%m/%Y").strftime("%Y-%m-%d"), float(x["valor"])] for x in s]
        print(f"   {len(selic)} registros, atual {selic[-1][1]}% a.a.")
    except Exception as e:
        print(f"   ⚠ Selic indisponível ({e}); painel segue sem ela")

    print("5/5 Montando dados.json…")
    bancos, idx_banco = [], {}
    mods, idx_mod = [], {}

    def banco_id(nome, cnpj):
        if cnpj not in idx_banco:
            idx_banco[cnpj] = len(bancos)
            bancos.append({"n": nome_banco(nome), "c": cnpj})
        return idx_banco[cnpj]

    def mod_id(seg, mod):
        chave = (seg, mod)
        if chave not in idx_mod:
            idx_mod[chave] = len(mods)
            pf = "FÍSICA" in seg.upper()
            mods.append({
                "id": len(mods),
                "seg": "PF" if pf else "PJ",
                "nome": mod,
                "curto": CURTOS.get(mod, mod),
                "pos": "Pós-fixado" in mod,
                "imob": mod.startswith("Financiamento imobiliário"),
            })
        return idx_mod[chave]

    # ordena por segmento/nome para o menu ficar estável
    for seg, mod in sorted({(l[1], l[2]) for l in linhas}, key=lambda k: (k[0], CURTOS.get(k[1], k[1]))):
        mod_id(seg, mod)

    serie = defaultdict(lambda: defaultdict(dict))  # mod -> data -> banco -> taxa a.a.
    mensal = defaultdict(lambda: defaultdict(dict))
    for data, seg, mod, banco, cnpj, tm, ta, pos in linhas:
        if ta is None or ta <= 0:  # taxa zero = registro sem operação real
            continue
        m, b = mod_id(seg, mod), banco_id(banco, cnpj)
        serie[m][data][b] = ta
        mensal[m][data][b] = tm

    atual, hist = {}, {}
    ref = datetime.strptime(ultimo["fimPeriodo"], "%Y-%m-%d")
    for m in range(len(mods)):
        datas_m = sorted(serie[m])
        ult = datas_m[-1]
        # modalidade sem dado recente (ex.: leasing parou de ser informado) sai do painel
        mods[m]["ativa"] = (ref - datetime.strptime(ult, "%Y-%m-%d")).days <= 70
        lista = sorted(serie[m][ult].items(), key=lambda kv: kv[1])
        med = statistics.median(v for _, v in lista)
        # 4º campo: 1 = taxa atípica (menos de 1/5 da mediana — costuma ser pouca operação ou linha especial)
        atual[m] = {"data": ult, "taxas": [[b, mensal[m][ult][b], ta,
                                            1 if ta < med / 5 and len(lista) >= 5 else 0]
                                           for b, ta in lista]}
        bancos_m = sorted({b for d in datas_m for b in serie[m][d]})
        hist[m] = {
            "datas": datas_m,
            "mediana": [round(statistics.median(serie[m][d].values()), 2) for d in datas_m],
            "min": [round(min(serie[m][d].values()), 2) for d in datas_m],
            "max": [round(max(serie[m][d].values()), 2) for d in datas_m],
            "bancos": {b: [serie[m][d].get(b) for d in datas_m] for b in bancos_m},
        }

    saida = {
        "atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "periodo": {"ini": ultimo["inicioPeriodo"], "fim": ultimo["fimPeriodo"]},
        "fonte": "Banco Central do Brasil — API Olinda (taxaJuros v2) e SGS 432",
        "bancos": bancos,
        "modalidades": mods,
        "atual": atual,
        "hist": hist,
        "selic": selic,
    }
    texto = json.dumps(saida, ensure_ascii=False, separators=(",", ":"))
    with open("dados.json", "w", encoding="utf-8") as f:
        f.write(texto)
    # dados.js: o index.html carrega este arquivo, então funciona até abrindo com duplo clique
    with open("dados.js", "w", encoding="utf-8") as f:
        f.write("window.DADOS=" + texto + ";")
    print(f"OK: {len(bancos)} instituições, {len(mods)} modalidades, {len(linhas)} taxas")


if __name__ == "__main__":
    sys.exit(main())
