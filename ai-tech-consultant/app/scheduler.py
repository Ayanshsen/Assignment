"""Optional daily sitemap sync. Enable with ENABLE_DAILY_INGESTION=1."""
import os

def start_scheduler():
    if os.getenv('ENABLE_DAILY_INGESTION','0')!='1': return None
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        from .ingestion import run_ingestion
        from .vision import process_pending_images
        import asyncio
        def daily_job():
            asyncio.run(run_ingestion())
            process_pending_images(limit=100)
        scheduler=BackgroundScheduler(timezone='UTC')
        scheduler.add_job(daily_job,'cron',hour=int(os.getenv('INGESTION_HOUR_UTC','2')),minute=0,id='daily-sitemap-sync',replace_existing=True)
        scheduler.start(); return scheduler
    except Exception as e:
        raise RuntimeError(f'Daily scheduler could not start: {e}')
