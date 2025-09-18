#!/usr/bin/env python3

import os
import requests
import json
from dotenv import load_dotenv
from time import sleep
from datetime import datetime

load_dotenv()
TEST_MODE = True
DEALER_ID_TO_FETCH = 2574


class MoneteasyActiveOfferFetcher:
    def __init__(self, dealer_id):
        self.api_url = "https://graphql.moneteasy.pl/public"
        self.token = None
        self.dealer_id = dealer_id
        print(f"### Moneteasy Active Offers Fetcher (Official Method) ###\n🏪 Wybrany sklep ID: {self.dealer_id}")
        if TEST_MODE:
            print(f"🧪 TRYB TESTOWY - maksymalnie 500 ofert")

    def authenticate(self):
        print("\n🔐 Autentykacja...")
        login = os.getenv("MONETEASY_LOGIN")
        password = os.getenv("MONETEASY_PASS")
        if not login or not password:
            print("❌ Brak danych logowania w .env")
            return False
        query = f'mutation {{ userSignIn(email: "{login}", password: "{password}") }}'
        response = requests.post(self.api_url, json={"query": query})
        data = response.json()
        if "errors" in data or not data.get("data", {}).get("userSignIn"):
            print(f"❌ Błąd autentykacji: {data.get('errors')}")
            return False
        self.token = data["data"]["userSignIn"]
        print("✅ Autentykacja udana!")
        return True

    def execute_query(self, query):
        headers = {"authorization": f"Bearer {self.token}"}
        response = requests.post(self.api_url, json={"query": query}, headers=headers, timeout=60)
        return response.json()

    def get_all_active_offers(self, batch_size=100, max_offers=None):
        all_offers, offset, dealer_name = [], 0, "Unknown"
        if TEST_MODE: max_offers = 500

        print(f"\n🚀 Pobieranie WYŁĄCZNIE AKTYWNYCH ofert dla dealera ID: {self.dealer_id}...")
        while True:
            # --- OFICJALNE ZAPYTANIE ZALECANE PRZEZ SUPPORT ---
            ACTIVE_OFFERS_QUERY = f"""
            query {{
                dealer(id: {self.dealer_id}) {{
                    id
                    name
                    offers(isActive: true, offset: {offset}, limit: {batch_size}) {{
                        id externalId price currency description url(type: redirect)
                        availability {{ id label sort attributes {{ key val }} }}
                        product {{
                            id name model ean isbn partNo rank minPrice maxPrice
                            offersCount averageRating opinionsCount mainPhotoUrl
                            url(type: product) discount previousPrice
                            producer {{ name }}
                            category {{ id name }}
                            specification {{ key val }}
                            photos {{ url order }}
                            richDescription {{ content strippedContent }}
                            priceHistory(days: 30) {{ dailyPrices {{ day value }} avg max min trend }}
                            opinionsCollection(limit: 3) {{ total items {{ author mark content timestamp }} }}
                        }}
                        dealer {{ id name }}
                    }}
                }}
            }}
            """
            print(f"📡 Pobieranie batch {offset}-{offset + batch_size}...")
            result = self.execute_query(ACTIVE_OFFERS_QUERY)

            if "errors" in result:
                print(f"❌ Błąd w zapytaniu:")
                for error in result['errors']:
                    message = error.get('message', 'Brak wiadomości')
                    locations = error.get('locations', [{}])[0]
                    print(f"   - Linia: {locations.get('line')}, Kolumna: {locations.get('column')}")
                    print(f"   - Wiadomość: {message}")
                break

            dealer_data = result.get('data', {}).get('dealer', {})
            if not dealer_data:
                print("❌ Nie znaleziono dealera o podanym ID.")
                break

            offers_batch = dealer_data.get('offers', [])

            if offset == 0 and dealer_data: dealer_name = dealer_data.get('name', 'Unknown')
            if not offers_batch:
                print("✅ Brak więcej aktywnych ofert - koniec.")
                break

            print(f"📦 Pobrano {len(offers_batch)} aktywnych ofert.")
            all_offers.extend(offers_batch)

            if max_offers and len(all_offers) >= max_offers:
                print(f"🛑 Osiągnięto limit {max_offers} ofert.")
                break
            if len(offers_batch) < batch_size: break
            offset += batch_size
            sleep(0.5)

        print(f"\n📊 PODSUMOWANIE: Pobrano {len(all_offers)} AKTYWNYCH ofert od '{dealer_name}'")
        if all_offers:
            safe_name = dealer_name.replace(".", "_").replace("/", "_").replace(" ", "_")
            filename = f"dealer_{self.dealer_id}_{safe_name}_ACTIVE_offers.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump({"metadata": {"total": len(all_offers)}, "offers": all_offers}, f, indent=2,
                          ensure_ascii=False)
            print(f"💾 Zapisano do: {filename}")


if __name__ == "__main__":
    fetcher = MoneteasyActiveOfferFetcher(dealer_id=DEALER_ID_TO_FETCH)
    if fetcher.authenticate():
        fetcher.get_all_active_offers()
    print("\n🎉🎉🎉 ZADANIE ZAKOŃCZONE! 🎉🎉🎉")
