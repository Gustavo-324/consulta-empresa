from flask import Flask, render_template, request, jsonify
import requests
from datetime import datetime, timedelta

app = Flask(__name__)

# Dicionário para rastrear requisições por IP
requisicoes_por_ip = {}

def formatar_cnpj(cnpj):
    cnpj = ''.join(filter(str.isdigit, cnpj))
    if len(cnpj) == 14:
        return f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"
    return cnpj

def verificar_limite(ip):
    agora = datetime.now()
    
    if ip not in requisicoes_por_ip:
        requisicoes_por_ip[ip] = []
    
    # Remover requisições com mais de 1 minuto
    requisicoes_por_ip[ip] = [
        req_time for req_time in requisicoes_por_ip[ip]
        if (agora - req_time).seconds < 60
    ]
    
    # Verificar limite de 3 requisições por minuto
    if len(requisicoes_por_ip[ip]) >= 3:
        return False
    
    requisicoes_por_ip[ip].append(agora)
    return True

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        ip = request.remote_addr
        
        if not verificar_limite(ip):
            return jsonify({
                "erro": "Limite de consultas atingido. Tente novamente em 1 minuto.",
                "tempo_bloqueio": 60
            }), 429
        
        cnpj_input = request.form.get("cnpj")
        cnpj_limpo = ''.join(filter(str.isdigit, cnpj_input))
        
        if len(cnpj_limpo) != 14:
            return jsonify({
                "erro": "CNPJ inválido. Deve conter 14 dígitos."
            }), 400
        
        url = f"https://publica.cnpj.ws/cnpj/{cnpj_limpo}"
        
        try:
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                json_data = response.json()
                est = json_data.get("estabelecimento", {})
                ies = est.get("inscricoes_estaduais", [])
                ie = ies[0].get("inscricao_estadual", "Não encontrada") if ies else "Não encontrada"
                
                dados = {
                    "razao_social": json_data.get("razao_social", "Não disponível"),
                    "nome_fantasia": est.get("nome_fantasia", "Não disponível"),
                    "cnpj": formatar_cnpj(json_data.get("cnpj_raiz", "")),
                    "inscricao_estadual": ie,
                    "situacao": est.get("situacao_cadastral", "Não disponível"),
                    "logradouro": est.get("logradouro", "Não disponível"),
                    "numero": est.get("numero", "Não disponível"),
                    "complemento": est.get("complemento", ""),
                    "bairro": est.get("bairro", "Não disponível"),
                    "cep": est.get("cep", "Não disponível"),
                    "cidade": est.get("cidade", {}).get("nome", "Não disponível"),
                    "estado": est.get("estado", {}).get("sigla", "Não disponível"),
                    "telefone": est.get("telefone1", "Não disponível"),
                    "email": est.get("email", "Não disponível"),
                }
                
                return jsonify({"dados": dados})
            
            elif response.status_code == 429:
                return jsonify({
                    "erro": "API bloqueada temporariamente. Tente novamente em 1 minuto.",
                    "tempo_bloqueio": 60
                }), 429
            
            else:
                return jsonify({
                    "erro": "CNPJ não encontrado na base de dados."
                }), 404
        
        except requests.Timeout:
            return jsonify({
                "erro": "Timeout ao conectar com a API. Tente novamente."
            }), 504
        
        except Exception as e:
            return jsonify({
                "erro": "Erro ao processar requisição. Tente novamente."
            }), 500
    
    return render_template("index.html")

@app.route("/get-dados", methods=["GET"])
def get_dados():
    # Endpoint para buscar dados da última consulta (se necessário)
    return jsonify({"erro": "Nenhuma consulta realizada"}), 400

if __name__ == "__main__":
    app.run(debug=True)