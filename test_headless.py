#!/usr/bin/env python3
"""
Playwright test to diagnose the jogador.html freezing issue.
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'Server'))

from playwright.async_api import async_playwright

async def test_jogador_page():
    # Start the Flask server in background
    import subprocess
    import time
    
    # Start Flask server
    server_proc = subprocess.Popen([
        sys.executable, os.path.join(os.path.dirname(__file__), 'Server', 'app.py')
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.path.join(os.path.dirname(__file__), 'Server'))
    
    # Wait for server to start
    time.sleep(3)
    
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            # Capture console logs
            page.on("console", lambda msg: print(f"[CONSOLE] {msg.type}: {msg.text}"))
            page.on("pageerror", lambda err: print(f"[PAGE ERROR] {err.message}"))
            page.on("console", lambda msg: print(f"[CONSOLE] {msg.type}: {msg.text}"))
            page.on("requestfailed", lambda req: print(f"[REQUEST FAILED] {req.url} {req.failure}"))
            page.on("request", lambda req: print(f"[REQUEST] {req.method} {req.url}"))
            page.on("response", lambda resp: print(f"[RESPONSE] {resp.status} {resp.url}"))
            
            # First, create a room via API
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.post("http://127.0.0.1:5000/api/salas", json={
                    "nome": "Test Room Headless",
                    "cenario": "escola",
                    "modo_votacao": "publica",
                    "jogadores": ["Ana", "Bruno", "Carla", "Diego", "Eva"]
                })
                data = resp.json()
                sala_id = data["sala"]["id"]
                print(f"Created room: {sala_id}")
                
                # Enter all 5 players
                for i in range(1, 6):
                    await client.post(f"http://127.0.0.1:5000/api/sala/{sala_id}/entrar", json={
                        "jogador_id": i,
                        "genero": "masculino",
                        "token": f"token-{i}"
                    })
                
                # Start the game
                await client.post(f"http://127.0.0.1:5000/api/sala/{sala_id}/iniciar", json={})
                print("Game started")
            
            # Now open the player page for player 1 (SD in this case)
            player_url = f"http://127.0.0.1:5000/jogador?sala={sala_id}&id=1"
            print(f"\n=== Opening player page: {player_url} ===")
            await page.goto(player_url, wait_until="networkidle", timeout=30000)
            
            # Wait a bit for the page to load
            await page.wait_for_timeout(3000)
            
            # Check the state
            print("\n=== Checking page state ===")
            
            # Check for "Conectando..." text
            conectando = await page.locator("#nomeJogador").inner_text()
            print(f"nomeJogador text: '{conectando}'")
            
            # Check modal
            modal_display = await page.locator("#modalGenero").evaluate("el => getComputedStyle(el).display")
            print(f"modalGenero display: {modal_display}")
            
            # Check carta
            carta_display = await page.locator("#imgPapel").evaluate("el => getComputedStyle(el).display")
            print(f"imgPapel display: {carta_display}")
            
            # Check painelHabilidades
            painel_hab_display = await page.locator("#painelHabilidades").evaluate("el => getComputedStyle(el).display")
            print(f"painelHabilidades display: {painel_hab_display}")
            
            # Check painelTask
            painel_task_display = await page.locator("#painelTask").evaluate("el => getComputedStyle(el).display")
            print(f"painelTask display: {painel_task_display}")
            
            # Check fase
            fase = await page.evaluate("() => document.querySelector('#metaRodada')?.innerText || 'N/A'")
            print(f"metaRodada text: '{fase}'")
            
            # Check role
            papel = await page.locator("#pillPapel").inner_text()
            print(f"pillPapel text: '{papel}'")
            
            # Get all console logs from page
            # Check network requests
            print("\n=== Network requests captured ===")
            
            await browser.close()
    
    finally:
        server_proc.terminate()
        server_proc.wait(timeout=5)

if __name__ == "__main__":
    asyncio.run(test_jogador_page())