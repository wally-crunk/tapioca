"""
api_verification.py - API key verification service for Tapioca
"""

import aiohttp
import asyncio
from rich.table import Table
from rich.markup import escape
from .config import TapiocaConfig
from rich.console import Console
from . import __version__

UA = f"Tapioca/{__version__}"

# Embedded PNG (base64).
# This tiny image keeps the upload minimal while being a valid PNG.
TEST_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAMAAAADAQMAAABs5if8AAAAAXNSR0IArs4c6QAAAANQTFRFAID/"
    "sftKHAAAAAtJREFUCFtjYAABAAAGAAGazSDjAAAAAElFTkSuQmCC"
)

console = Console()

def _invalid_key_msg(detail: str) -> str:
    """Generate standardized invalid API key message"""
    return f"Invalid API key - {detail}"

async def verify_imgbb(session, api_key, timeout=10):
    """Verify ImgBB API key by attempting to upload and delete a tiny test image"""
    # Use embedded 2x2 PNG
    base64_image = TEST_PNG_BASE64

    # Try to upload the test image
    data = {
        'key': api_key,
        'image': base64_image,
        'name': 'tapioca_test'
    }
    
    async with session.post('https://api.imgbb.com/1/upload', data=data, timeout=timeout) as response:
        if response.status != 200:
            return "ImgBB", False, _invalid_key_msg(f"{response.status} {response.reason}")
        
        # Upload succeeded - try to clean up
        result = await response.json()
        if 'data' in result and 'delete_url' in result['data']:
            try:
                async with session.get(result['data']['delete_url'], timeout=timeout) as del_response:
                    if del_response.status != 200:
                        console.print(f"[yellow][WARN][/yellow] ImgBB cleanup failed: {del_response.status}")
            except Exception:
                console.print(f"[yellow][WARN][/yellow] ImgBB cleanup failed: connection error")
        else:
            console.print(f"[yellow][WARN][/yellow] ImgBB cleanup unavailable: no delete URL")
        
        return "ImgBB", True, None


async def verify_ptpimg(session, api_key, timeout=10):
    """Verify PTPImg API key using minimal zero-byte test"""
    headers = {
        'referer': 'https://ptpimg.me/index.php',
        'Accept': '*/*',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive'
    }
    
    data = aiohttp.FormData()
    data.add_field('api_key', api_key)
    data.add_field('file-upload[]', 
                    b"",  # zero-byte file
                    filename="verify.txt",
                    content_type="text/plain")
    
    async with session.post(
        "https://ptpimg.me/upload.php",
        data=data,
        headers=headers,
        timeout=timeout
    ) as response:
        if response.status == 200:
            return "PTPImg", True, None
        return "PTPImg", False, _invalid_key_msg(f"{response.status} {response.reason}")


async def verify_ra_sungod(session, api_key, timeout=10):
    """Verify Ra.thesungod API key"""
    data = {
        'api_key': api_key,
        'link': ''
    }
    
    async with session.post(
        "https://thesungod.xyz/api/image/rehost_new",
        data=data,
        timeout=timeout
    ) as response:
        # 400 means auth worked but link was invalid (expected)
        if response.status == 400:
            return "Ra.thesungod", True, None
        return "Ra.thesungod", False, _invalid_key_msg(f"{response.status} {response.reason}")


async def verify_discogs(session, api_key, timeout=10):
    """Verify Discogs API key"""
    headers = {
        'Authorization': f'Discogs token={api_key}',
        'User-Agent': UA,
    }
    async with session.get(
        "https://api.discogs.com/oauth/identity",
        headers=headers,
        timeout=timeout
    ) as response:
        if response.status == 200:
            return "Discogs", True, None
        return "Discogs", False, _invalid_key_msg(f"{response.status} {response.reason}")


async def verify_gazelle_tracker(session, api_key: str, url: str, name: str, timeout=10):
    """Verify Gazelle tracker (RED/OPS) API key and get username"""
    headers = {
        'Authorization': api_key,
        'User-Agent': UA,
    }
    api_url = f"{url}/ajax.php?action=index"
    
    async with session.get(
        api_url,
        headers=headers,
        timeout=timeout
    ) as response:
        if response.status != 200:
            return name, False, _invalid_key_msg(f"{response.status} {response.reason}")
        
        data = await response.json()
        if 'response' in data:
            resp = data['response']
            if 'username' in resp and 'id' in resp:
                return name, True, f"Hello {resp['username']} (ID: {resp['id']})"
        return name, False, _invalid_key_msg("no user details found")


# Service lookup table: key_name -> (verify_function, display_name)
API_SERVICES = {
    'ra_sungod_key': (verify_ra_sungod, "Ra.thesungod.xyz"),
    'ptpimg_key': (verify_ptpimg, "PTPImg.me"),
    'imgbb_key': (verify_imgbb, "ImgBB.com"),
    'discogs_key': (verify_discogs, "Discogs.com"),
}


async def verify_with_retry(verify_func, service_name, *args, max_retries=2, timeout=10):
    """Wrapper to add retry logic with exponential backoff"""
    for attempt in range(max_retries + 1):
        try:
            return await verify_func(*args, timeout=timeout)
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            if attempt == max_retries:
                return service_name, False, f"Connection failed after {max_retries + 1} attempts"
            
            delay = 1 * (2 ** attempt)  # Exponential backoff: 1s, 2s, 4s...
            console.print(f"[yellow]Retrying {service_name} in {delay}s...[/yellow]")
            await asyncio.sleep(delay)
        except Exception as e:
            # Catch-all to prevent crashes and surface a helpful message
            return service_name, False, f"Unexpected error: {type(e).__name__}: {e}"


async def verify_api_keys(config: TapiocaConfig):
    """Verify all configured API keys"""
    console.print("[cyan][INFO][/cyan] Verifying API Keys...")
    
    api_keys = config.api_keys 
    
    # Apply a session-wide timeout in addition to per-call timeouts
    session_timeout = aiohttp.ClientTimeout(total=40)
    async with aiohttp.ClientSession(headers={"User-Agent": UA}, timeout=session_timeout) as session:
        tasks = []
        
        # API service keys
        for key_name, (verify_func, service_name) in API_SERVICES.items():
            api_key = getattr(api_keys, key_name)
            if api_key:
                tasks.append(verify_with_retry(verify_func, service_name, session, api_key))
            
        # Gazelle tracker API keys
        for tracker_name, tracker in config.trackers.items():
            if tracker.api_key:
                tasks.append(verify_with_retry(verify_gazelle_tracker, tracker_name.upper(),
                    session,
                    tracker.api_key,
                    tracker.url,
                    tracker_name.upper()
                ))

        # Run all verifications concurrently
        # verify_with_retry handles expected and unexpected exceptions and returns a tuple
        results = await asyncio.gather(*tasks)
    
        # Display results
        table = Table(title="API Key Verification Results")
        table.add_column("Service", style="cyan", no_wrap=True)
        table.add_column("Status", style="bold", no_wrap=True)
        table.add_column("Details", style="yellow")
        
        for service, status, details in results:
            status_str = "[green]✓ Valid[/green]" if status else "[red]✗ Invalid[/red]"
            # Clean up and format the details and escape rich markup
            if details:
                details = escape(str(details).strip()[:100])  # Limit length and escape markup
            table.add_row(service, status_str, details or "")
        
        if not results:
            table.add_row("No Keys", "[yellow]⚠ Warning[/yellow]", "No API keys configured")
        
        console.print(table)
        
        # Return True if all verifications passed
        if results:
            return all(status for _, status, _ in results)
        return False  # No keys configured
