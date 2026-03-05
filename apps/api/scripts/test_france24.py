from core.ingestion.connectors.rss_connector import RSSConnector
from configs.settings import settings

c = RSSConnector('https://www.france24.com/ar/rss')
docs = c.fetch_documents(limit=10, hours_back=settings.RSS_HOURS_BACK)
print('Fetched', len(docs), 'documents')
for i,d in enumerate(docs[:5],1):
    print(i, d.title, 'len(content)=', len(d.content))
