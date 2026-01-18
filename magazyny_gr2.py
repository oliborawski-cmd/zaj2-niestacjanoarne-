import streamlit as st
from supabase import create_client, Client
import pandas as pd

# --- KONFIGURACJA ---
# Pobieranie kluczy z st.secrets (bezpieczny sposób)
try:
    SUPABASE_URL = st.secrets["supabase"]["url"]
    SUPABASE_KEY = st.secrets["supabase"]["key"]
except FileNotFoundError:
    st.error("Nie znaleziono pliku secrets.toml ani sekretów w chmurze.")
    st.stop()

# Inicjalizacja klienta Supabase
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Ustawienia strony
st.set_page_config(page_title="Menedżer Produktów", layout="wide")
st.title("📦 System Zarządzania Magazynem")

# --- FUNKCJE POMOCNICZE ---

def load_data(table_name):
    """Pobiera wszystkie dane z podanej tabeli."""
    response = supabase.table(table_name).select("*").execute()
    return response.data

def get_categories_map():
    """Pobiera kategorie i tworzy mapę {id: nazwa} oraz {nazwa: id}."""
    data = load_data("kategorie")
    if not data:
        return {}, {}
    id_to_name = {item['id']: item['nazwa'] for item in data}
    name_to_id = {item['nazwa']: item['id'] for item in data}
    return id_to_name, name_to_id

# --- INTERFEJS UŻYTKOWNIKA ---

tab1, tab2 = st.tabs(["📂 Kategorie", "🛒 Produkty"])

# === ZAKŁADKA 1: KATEGORIE ===
with tab1:
    st.header("Zarządzanie Kategoriami")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("Lista Kategorii")
        cat_data = load_data("kategorie")
        if cat_data:
            df_cat = pd.DataFrame(cat_data)
            # Ukrywamy ID dla estetyki, ale jest w danych
            st.dataframe(df_cat, use_container_width=True)
        else:
            st.info("Brak kategorii w bazie.")

    with col2:
        st.subheader("Dodaj / Usuń")
        
        # Formularz dodawania
        with st.form("add_category_form"):
            new_cat_name = st.text_input("Nazwa kategorii")
            new_cat_desc = st.text_area("Opis kategorii")
            submitted_cat = st.form_submit_button("Dodaj kategorię")
            
            if submitted_cat:
                if new_cat_name:
                    try:
                        supabase.table("kategorie").insert({
                            "nazwa": new_cat_name, 
                            "opis": new_cat_desc
                        }).execute()
                        st.success("Dodano kategorię!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Błąd: {e}")
                else:
                    st.warning("Nazwa jest wymagana.")

        st.divider()
        
        # Usuwanie
        if cat_data:
            cat_options = {cat['nazwa']: cat['id'] for cat in cat_data}
            cat_to_delete = st.selectbox("Wybierz kategorię do usunięcia", options=list(cat_options.keys()))
            
            if st.button("Usuń wybraną kategorię", type="primary"):
                try:
                    # Najpierw sprawdzamy czy kategoria jest używana w produktach
                    # (opcjonalne zabezpieczenie, zależy od ustawień foreign key w SQL)
                    cat_id = cat_options[cat_to_delete]
                    supabase.table("kategorie").delete().eq("id", cat_id).execute()
                    st.success("Usunięto!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Nie można usunąć (może być powiązana z produktami): {e}")

# === ZAKŁADKA 2: PRODUKTY ===
with tab2:
    st.header("Zarządzanie Produktami")
    
    # Pobieramy mapowanie kategorii, aby wyświetlać nazwy zamiast ID
    id_map, name_map = get_categories_map()
    
    col_prod1, col_prod2 = st.columns([3, 1])
    
    with col_prod1:
        st.subheader("Lista Produktów")
        prod_data = load_data("produkty")
        
        if prod_data:
            df_prod = pd.DataFrame(prod_data)
            
            # Zamiana ID kategorii na nazwę dla czytelności
            if 'kategorie_id' in df_prod.columns:
                df_prod['kategoria'] = df_prod['kategorie_id'].map(id_map)
            
            # Wybieramy i porządkujemy kolumny do wyświetlenia
            display_cols = ['id', 'nazwa', 'liczba', 'cena', 'kategoria']
            # Filtrujemy tylko te kolumny, które faktycznie istnieją
            final_cols = [c for c in display_cols if c in df_prod.columns]
            
            st.dataframe(df_prod[final_cols], use_container_width=True)
        else:
            st.info("Brak produktów.")

    with col_prod2:
        st.subheader("Akcje")
        
        # Sprawdzamy czy są kategorie, bo bez nich nie dodamy produktu (Foreign Key)
        if not name_map:
            st.warning("Najpierw dodaj przynajmniej jedną kategorię!")
        else:
            with st.form("add_product_form"):
                p_name = st.text_input("Nazwa produktu")
                p_count = st.number_input("Liczba sztuk", min_value=0, step=1)
                p_price = st.number_input("Cena", min_value=0.0, step=0.01, format="%.2f")
                p_cat_name = st.selectbox("Kategoria", options=list(name_map.keys()))
                
                submitted_prod = st.form_submit_button("Dodaj produkt")
                
                if submitted_prod:
                    if p_name:
                        try:
                            supabase.table("produkty").insert({
                                "nazwa": p_name,
                                "liczba": int(p_count),
                                "cena": float(p_price),
                                "kategorie_id": name_map[p_cat_name]
                            }).execute()
                            st.success("Produkt dodany!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Błąd bazy danych: {e}")
                    else:
                        st.warning("Nazwa jest wymagana.")
            
            st.divider()
            
            # Usuwanie produktu
            if prod_data:
                # Tworzymy listę do wyboru: "ID: Nazwa"
                prod_options = {f"{p['id']}: {p['nazwa']}": p['id'] for p in prod_data}
                p_to_delete = st.selectbox("Wybierz produkt do usunięcia", options=list(prod_options.keys()))
                
                if st.button("Usuń produkt", type="primary"):
                    p_id = prod_options[p_to_delete]
                    try:
                        supabase.table("produkty").delete().eq("id", p_id).execute()
                        st.success("Produkt usunięty!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Błąd: {e}")
