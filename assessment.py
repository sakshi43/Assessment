import scrapy
import traceback
import pandas as pd
from scrapy.spidermiddlewares.httperror import HttpError

class Assignment(scrapy.Spider):
    name = "Books"
    start_urls = ["http://books.toscrape.com/"]

    # 1. RETRY LOGIC: Configure via custom_settings
    custom_settings = {
        'RETRY_ENABLED': True,
        'RETRY_TIMES': 3,  # Retry failed requests up to 3 times
        'RETRY_HTTP_CODES': [500, 502, 503, 504, 408], # Standard retry codes
        'DOWNLOAD_TIMEOUT': 15,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.data = []

    def parse(self, response):
        """Primary parsing logic with internal error handling"""
        try:
            for book in response.css("article.product_pod"):
                title = book.css("h3 a::attr(title)").get()
                price = book.css("p.price_color::text").get()
                availability = ''.join(
                    book.css("p.instock.availability::text").getall()
                ).strip()
                rating=book.css("p.star-rating::attr(class)").get()
                rating_num=rating.replace("star-rating","").strip()

                if not title or not price:
                    continue

                item = {
                    "title": title,
                    "price": price,
                    "availability": availability,
                    "rating_num":rating_num
                }

                self.data.append(item)
                yield item

            # Trigger pagination
            yield from self.handle_pagination(response)

        except Exception as e:
            self.logger.error(f"Parsing failed for {response.url}")
            self.logger.debug(traceback.format_exc())

    def handle_pagination(self, response):
        page = response.meta.get("page", 1)
        next_page = response.css("li.next a::attr(href)").get()

        # Limit to 5 pages as per your original logic
        if next_page and page < 5:
            yield response.follow(
                next_page,
                callback=self.parse,
                errback=self.error_handler, # 2. ERROR HANDLING: Catch request failures
                meta={"page": page + 1}
            )

    def error_handler(self, failure):
        """3. GLOBAL ERROR HANDLER: Logs connection/HTTP errors"""
        self.logger.error(repr(failure))

        if failure.check(HttpError):
            response = failure.value.response
            self.logger.error(f'HttpError on {response.url}')
        
    def close(self, reason):
        """Saves data to CSV once the crawl is finished"""
        if self.data:
            df = pd.DataFrame(self.data)
            df.to_csv("books.csv", index=False)
            self.logger.info(f"Spider closed ({reason}). Data saved to books.csv")
        else:
            self.logger.warning("No data collected.")