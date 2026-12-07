#!/usr/bin/env python3
import asyncio
import os
import sys
import subprocess
import httpx
from playwright.async_api import async_playwright

async def test():
    # Start Flask server
    server_proc = subprocess.Popen([
        sys.executable, os.path.join(os.path.dirname(__file__), 'Server', 'app.py')
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.path.join(os.path.dirname(__file__), 'Server'))
    
    import time
    time.sleep(3)
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            # Capture all console messages
            page.on('console', lambda msg: print(f'[CONSOLE] {msg.type}: {msg.text}'))
            page.on('pageerror', lambda err: print(f'[PAGE ERROR] {err.message}'))
            page.on('request', lambda req: print(f'[REQUEST] {req.method} {req.url}'))
            page.on('response', lambda resp: print(f'[RESPONSE] {resp.status} {resp.url}'))
            
            async with httpx.AsyncClient() as client:
                resp = await client.post('http://127.0.0.1:5000/api/salas', json={
                    'nome': 'Test Room', 'cenario': 'escola', 'modo_votacao': 'publica',
                    'jogadores': ['Ana', 'Bruno', 'Carla', 'Diego', 'Eva']
                })
                sala_id = resp.json()['sala']['id']
                print(f'Sala: {sala_id}')
                
                for i in range(1, 6):
                    await client.post(f'http://127.0.0.1:5000/api/sala/{sala_id}/entrar', json={
                        'jogador_id': i, 'genero': 'masculino', 'token': f'token-{i}'
                    })
                
                await client.post(f'http://127.0.0.1:5000/api/sala/{sala_id}/iniciar', json={})
                
                # Open player page
                player_url = f'http://127.0.0.1:5000/jogador?sala={sala_id}&id=1'
                print(f'Opening: {player_url}')
                await page.goto(player_url, wait_until='networkidle', timeout=30000)
                
                await page.wait_for_timeout(3000)
                
                # Check the state
                print('\n=== Page state ===')
                nomeJogador = await page.locator('#nomeJogador').inner_text()
                print(f'nomeJogador: {nomeJogador}')
                
                modal_display = await page.locator('#modalGenero').evaluate('el => getComputedStyle(el).display')
                print(f'modalGenero display: {modal_display}')
                
                modal_exists = await page.locator('#modalGenero').count()
                print(f'modalGenero exists: {modal_exists}')
                
                script_loaded = await page.evaluate('typeof atualizar === "function"')
                print(f'atualizar function exists: {script_loaded}')
                
                # Check if modal is in DOM but hidden
                modal_html = await page.locator('#modalGenero').inner_html()
                print(f'modalGenero HTML length: {len(modal_html)}')
                
                # Check sessionStorage
                token_key = await page.evaluate(f"""() => sessionStorage.getItem('sds_token_{{localStorage.getItem('sds_session_...')}}""")
                # Actually, let's check the token key pattern
                tokens = await page.evaluate("""() => {
                    const keys = [];
                    for (let i = 0; i < sessionStorage.length; i++) {
                        keys.push(sessionStorage.key(i) + '=' + sessionStorage.getItem(sessionStorage.key(i)));
                    }
                    return keys;
                }""")
                print(f'sessionStorage tokens: {tokens}')
                
                await browser.close()
    
    finally:
        server_proc.terminate()
        server_proc.wait(timeout=5)

if __name__ == "__main__":
    # Start Flask server
    server_proc = subprocess.Popen([
        sys.executable, os.path.join(os.path.dirname(__file__), 'Server', 'app.py')
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.path.join(os.path.dirname(__file__), 'Server'))
    
    import time
    time.sleep(3)
    
    try:
        asyncio.run(test())
    finally:
        server_proc.terminate()
        server_proc.wait(timeout=5)
