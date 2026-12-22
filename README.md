# CE491 · Model 6
Gebze Teknik Üniversitesi bitirme projesi • Deprem sonrası betonarme eleman hasarı için araştırma prototipi.

Bu paket Model-4.2 deposunun b45d5afccaa9553cb15c385eea37aeff2aef8431 sürümündeki R4 uygulama kodunu ve Model 5 A–B karşılaştırmasını birleştirir. Yeniden eğitim yapılmadı. Model 5 katsayıları model5_width.npz içinde bulunur.

## Kurulum
- Yeni depo için CE491_Model6_Tam_Paket.zip dosyasını çıkarın. Dosyaları ve klasörleri yapısını koruyarak depo köküne yükleyin. app.py ve model/ aynı seviyede olmalı. ZIP dosyasının kendisini yüklemeyin.
- Mevcut R4 kopyası için yalnız CE491_Model6_Guncelleme.zip yeterli. Kök dizindeki aynı adlı dosyaları değiştirin. model/ ve diğer R4 dosyalarını koruyun.
- Python 3.12 ile yerel çalıştırma için aşağıdaki komutları proje dizininde kullanın.

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit'te giriş dosyası app.py. Sol menüde MODEL 6 görünmeli. Eleman analizi ve doğruluk testi için Secrets gerekmiyor. Supabase ortak deposu isteğe bağlıdır. Kamuya açık uygulamada özel depoyu etkinleştirmeyin. Sunucu erişim anahtarlarını ve kullanıcı verilerini GitHub'a yüklemeyin. Bina kayıtları için erişimi kısıtlı uygulama ve ayrı Supabase yapılandırması gereklidir.

## İlk deneme
1. ornek_sentetik.png ile genişlik alanını boş bırakarak analiz yapın. Referans kartı algılanırsa ArUco ve alt piksel ölçümü çalışır. Bu görüntü yazılım denemesidir.
2. Kartlı yeni fotoğraf için PDF'yi gerçek boyutta basın. Siyah karenin iki kenarı 50 mm olmalı. Beyaz kenarlığı tam gösterin. Kartı çatlağın soluna, aynı düzleme, ÜST oku yukarıya bakacak şekilde koyun. Ölçüm alanı siyah karenin sağından 13–63 mm uzaklıktaki 50 × 50 mm bölgedir. Yeşil alan ve turkuaz işareti kontrol edin.
3. Kart olmayan çatlak fotoğrafında ölçüm girilmemişse ve ana model A veya B öneriyorsa, ek yapısal hasar adayı bulunmadığı ve çatlak sinyali alındığı durumda Model 5 ikinci görüş sağlar. Ana sınıfı değiştirmez. İki model özellikleri paylaşır. Uyumları bağımsız doğrulama sayılmaz.
4. CSV'de nihai_sinif, model5_ab ve model5_durum alanlarını inceleyin. Model 5 aralık dışına çıkarsa sınıf önermez. Manuel ölçüm, kart ölçümü, burkulma ve ağır hasar kuralları korunur. Burkulma şiddeti mevcut tek YOLO etiketiyle her zaman ayrıştırılamaz.

Testler için proje dizininde python -m unittest çalıştırın. Kod testleri saha performansını doğrulamaz. Sonuçlar resmî hasar tespiti, giriş izni veya yapı güvenliği kararı için kullanılamaz.
