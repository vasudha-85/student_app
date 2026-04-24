"""
Data Fetcher Module
Polls the listener API to fetch notifications and process them
Converts listener data format to student data format
"""
import requests
import logging
import threading
import time
from typing import Callable, Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class ListenerPoller:
    """Poll listener API for notifications and process them"""
    
    def __init__(
        self,
        listener_url: str = "http://localhost:8018",
        poll_interval: float = 1.0,
        enabled: bool = True
    ):
        """
        Initialize listener poller
        
        Args:
            listener_url: Base URL of listener service
            poll_interval: Polling interval in seconds
            enabled: Whether listener polling is enabled
        """
        self.listener_url = listener_url
        self.poll_interval = poll_interval
        self.enabled = enabled
        self.is_running = False
        self.thread: Optional[threading.Thread] = None
        self.callbacks = {
            'notification': [],
            'error': []
        }
    
    def on(self, event: str, callback: Callable):
        """
        Register callback for event
        
        Args:
            event: Event name ('notification', 'error')
            callback: Callback function
        """
        if event in self.callbacks:
            self.callbacks[event].append(callback)
    
    def _trigger_callback(self, event: str, data: Any):
        """Trigger all callbacks for an event"""
        for callback in self.callbacks.get(event, []):
            try:
                callback(data)
            except Exception as e:
                logger.error(f"Error in callback: {e}")
    
    def start(self):
        """Start polling listener in background thread"""
        if not self.enabled:
            logger.info("⚠️ Listener polling is disabled")
            return
        
        if self.is_running:
            logger.warning("Listener poller already running")
            return
        
        self.is_running = True
        self.thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.thread.start()
        logger.info(f"✅ Listener poller started (URL: {self.listener_url})")
    
    def stop(self):
        """Stop polling listener"""
        self.is_running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("🛑 Listener poller stopped")
    
    def _poll_loop(self):
        """Main polling loop - optimized for low latency"""
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while self.is_running:
            try:
                # Fetch latest notification with reduced timeout for faster response
                response = requests.get(
                    f"{self.listener_url}/notifications/latest",
                    timeout=2  # Reduced from 5s to 2s
                )
                
                if response.status_code == 200:
                    data = response.json()
                    notification = data.get('notification')
                    
                    if notification:
                        # Minimal logging for performance
                        logger.debug(f"📨 Fetched: Student {notification.get('server_id')}")
                        self._trigger_callback('notification', notification)
                    
                    consecutive_errors = 0  # Reset on successful request
                else:
                    consecutive_errors += 1
            
            except requests.exceptions.ConnectionError as e:
                consecutive_errors += 1
                if consecutive_errors == 1:
                    logger.warning(f"⚠️ Cannot connect to listener at {self.listener_url}")
                if consecutive_errors > max_consecutive_errors:
                    logger.error(f"❌ Too many connection errors, pausing listener polling")
                    self._trigger_callback('error', {
                        'type': 'connection_failed',
                        'message': f'Cannot connect to listener after {consecutive_errors} attempts'
                    })
                    # Wait longer before retrying
                    time.sleep(10)
                    consecutive_errors = 0
            
            except requests.exceptions.Timeout:
                logger.warning("⚠️ Listener request timeout")
                consecutive_errors += 1
            
            except Exception as e:
                logger.error(f"❌ Error polling listener: {e}")
                consecutive_errors += 1
                self._trigger_callback('error', {
                    'type': 'polling_error',
                    'message': str(e)
                })
            
            # Wait before next poll
            time.sleep(self.poll_interval)
    
    def get_health(self) -> Dict[str, Any]:
        """Check listener health status"""
        try:
            response = requests.get(
                f"{self.listener_url}/listener",
                timeout=3
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "status": "healthy",
                    "listener_url": self.listener_url,
                    "notifications_in_queue": data.get('notifications_count', 0),
                    "polling_enabled": self.enabled,
                    "is_running": self.is_running
                }
        except Exception as e:
            logger.warning(f"⚠️ Listener health check failed: {e}")
        
        return {
            "status": "unhealthy",
            "listener_url": self.listener_url,
            "error": "Cannot reach listener service",
            "polling_enabled": self.enabled,
            "is_running": self.is_running
        }


# Global instance
_listener_poller = None


def get_listener_poller(
    listener_url: str = "http://localhost:8018",
    poll_interval: float = 1.0,
    enabled: bool = True
) -> ListenerPoller:
    """Get or create global listener poller instance"""
    global _listener_poller
    if _listener_poller is None:
        _listener_poller = ListenerPoller(listener_url, poll_interval, enabled)
    return _listener_poller
