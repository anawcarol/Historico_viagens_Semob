import time
import threading
from datetime import datetime
from api.controllers.api import app, processador

def executar_monitoramento_continuo():
    """Executa o monitoramento contínuo em background para TODAS as linhas ativas"""
    print("🔄 Iniciando monitoramento contínuo em background (Modo Banco de Dados)...")
    
    while True:
        try:
            # 1. Busca todas as linhas que estão operando agora (via banco FONTE)
            linhas_para_monitorar = processador.geo_service.listar_linhas_ativas()
            
            if not linhas_para_monitorar:
                print(f"[{datetime.now().strftime('%H:%M')}] ⚠️ Nenhuma linha ativa. Aguardando...")
                time.sleep(60)
                continue

            # 2. Itera sobre cada linha
            for linha in linhas_para_monitorar:
                # Processa e salva no banco de HISTÓRICO se houver eventos
                processador.processar_posicoes_linha(linha)
                time.sleep(0.05) 
            
            time.sleep(30) 
            
        except Exception as e:
            print(f"❌ Erro crítico no loop de monitoramento: {e}")
            time.sleep(60)

if __name__ == "__main__":
    thread_monitoramento = threading.Thread(target=executar_monitoramento_continuo)
    thread_monitoramento.daemon = True
    thread_monitoramento.start()
    
    print("🚀 Servidor de Monitoramento de Ônibus iniciando...")
    print("🌐 Acesse: http://localhost:5000")
    print("📚 Documentação Swagger: http://localhost:5000/docs/")
    
    app.run(host='0.0.0.0', port=5000, debug=False)