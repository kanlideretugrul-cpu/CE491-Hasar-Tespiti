# CE491 · Model 6.1

Bu güncelleme kurulu Model 6 içindir. ZIP'i çıkarıp içeriğini app.py dosyasının bulunduğu klasöre kopyalayın. Aynı isimli dosyaları değiştirin. model/ klasörünü, model5_width.npz dosyasını ve Streamlit Secrets ayarlarını koruyun. Uygulama yeniden başladığında sol üstte MODEL 6.1 yazmalı.

## Karar akışı
- Ekran, CSV ve doğruluk testi aynı karar fonksiyonunu kullanır. Sonuç bir eleman ön tahminidir. Model yeniden eğitilmedi.
- YOLO'nun çıkış filtresini geçen çekirdek ezilmesi veya donatı kopması adayı D önerir. Düşük skor da bu kuralı tetikler. Yanlış pozitif tespitler sınıfı yükseltebilir. Skor, D olasılığı veya şiddeti değildir.
- MRDenseNet D önerirse veya donatı burkulması bulunursa çatlak ölçümü çalışmaz. Burkulmada C ve D oyları sayılır. Eşitlikte doğrulama sırasındaki ilk uygun oy kullanılır. İkisi de yoksa geçici C önerilir. YOLO tek başına burkulma şiddetini ayırmaz.
- Manuel genişlik ve kart ölçümü öncelikleri korunur. Geçerli kartla uyuşmazlıkta kartın sınıfı önerilir, görsel C korunur. Sınıra yakın veya yetersiz kartta görsel tahmin kullanılır. O tahminiyle çelişen çatlak adayında A ve B oyları sayılır. İkisi de yoksa geçici A gösterilir.
- Tüm görsel oylar yapısal sınıfları reddeder, YOLO bulgusu ve manuel ölçüm de yoksa sıva olasılığı gösterilir. Eğitimde sıva ve uygun olmayan görüntüler ortak etikette toplanmıştır. Bu yüzden sıva ayrımı kesin değildir.
- Kontrol işaretli ön tahminler otomatik bina kaydına aktarılmaz. Testte yanlış ön tahminler yanlış sayılır. Gerçek performans için ayrı etiketli fotoğraflarla yeniden test edin. Yazılım testleri için python -m unittest çalıştırın.

Resmî hasar tespiti, binaya giriş veya kullanım güvenliği kararı için kullanmayın.
