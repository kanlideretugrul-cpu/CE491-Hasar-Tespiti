# CE491 • Model 6.2

## Kurulum
Model 6.1'in çalışan kopyasını saklayın. Bu arşivi açıp içindeki dosyaları mevcut Model 6.1 deposunun köküne (app.py ile aynı dizine) kopyalayın. Mevcut model/ klasörünü, model5_width.npz ve diğer kaynakları koruyun. Bağımlılıkları ve Supabase ayarlarını değiştirmeyin. Gizli anahtarları depoya koymayın. Uygulama açılınca sol üstte MODEL 6.2 yazmalıdır. Yeni bir test oturumu başlatın.

## Kural değişiklikleri
* Ölçeksiz O tahminini değiştirmek için hem SDNET hem DeepCrack adayı ve ek olarak A/B üye oyu veya en az 0,50 skorlu YOLO beton çatlağı gerekir. Bir kutu, tek yama veya tek maske pikseli kendi başına yetmez. Çelişkide O ön tahmininin yanında saha kontrolü uyarısı çıkar. O bir güvenlik onayı değildir.
* 0,50 altında kalan kabuk ezilmesi veya dökülmesi tek başına sınıfı yükseltmez. Açığa çıkmış donatı adayı varsa, yapısal sınıf verilen bir elemanda küçük manuel çatlak ölçüsü sınıfı B altına düşürmez. Puanlar kalibre edilmiş olasılık değildir.
* Ağır hasar ve burkulma önceliği korunur. Düşük skorlu çekirdek ezilmesi de D ön tahmini doğurabilir. Yanlış pozitif riski vardır. Model 5 yalnızca yardımcıdır.
* Görsel çoğunluk kapsam dışı oyu verdiğinde, ölçüm ve güçlü ek yapısal bulgu yoksa sıva olasılığı gösterilir. Ağır hasar ve burkulma önce değerlendirilir. Bu, sıva için özel eğitilmiş bir sınıflandırıcı değildir.
* Doğruluk sayfası kapsam dışı örnekleri ayrı sayar. Makro F1 yapısal referansların tamamı üzerinden hesaplanır. İşlenemeyen dosyalar hata listesinde tutulur.

## Sınırlar
Ağırlıklar yeniden eğitilmedi. 113 eski test örneği geliştirme için kullanıldı. Bağımsız doğrulama için yeni binalardan etiketli görüntüler gerekir. Saha güvenliği veya resmî hasar kararı için kullanmayın. Yazılım testleri proje dizininde python -m unittest ile çalıştırılır.
