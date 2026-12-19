import streamlit as st
import requests

# Заголовок приложения
st.title("🔗 URL Shortener")
st.markdown("Введите длинный URL и получите короткую ссылку")

# Поле ввода для URL
long_url = st.text_input("Длинный URL:", placeholder="https://example.com/very/long/path")

# Кнопка для создания короткой ссылки
if st.button("Сократить", type="primary"):
    if not long_url:
        st.warning("Пожалуйста, введите URL")
    else:
        try:
            # Отправляем запрос на Backend
            response = requests.post(
                "http://localhost:8000/api/links",
                json={"long_url": long_url},
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                data = response.json()
                short_url = data["short_url"]
                
                # Отображаем результат
                st.success("✅ Короткая ссылка создана!")
                st.markdown(f"**Короткий URL:** [{short_url}]({short_url})")
                st.code(short_url)
                
            elif response.status_code == 422:
                st.error("❌ Некорректный URL. Убедитесь, что он начинается с http:// или https://")
            else:
                st.error(f"❌ Ошибка: {response.status_code} - {response.text}")
                
        except requests.ConnectionError:
            st.error("❌ Не удалось подключиться к серверу. Убедитесь, что Backend запущен на localhost:8000")
        except Exception as e:
            st.error(f"❌ Произошла ошибка: {str(e)}")

# Информация о приложении
st.markdown("---")
st.markdown("**Как это работает:**")
st.markdown("1. Введите длинный URL в поле выше")
st.markdown("2. Нажмите кнопку 'Сократить'")
st.markdown("3. Используйте полученную короткую ссылку")