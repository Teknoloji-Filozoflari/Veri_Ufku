"""Öğren'in etkileşimli mini laboratuvarları için ince Qt köprüsü.

Proje, dosya ya da ağ yok; yalnız tohumlu yapay veri ve yerel hesap.
"""

from PySide6.QtCore import QObject, Slot

from veri_ufku.learning import play_lab


def safe(call, *args):
    try:
        return call(*args)
    except (ValueError, TypeError) as error:
        return dict(error=str(error))


class PlayLabController(QObject):
    @Slot(int, result="QVariantMap")
    def regressionData(self, seed):
        return safe(play_lab.regression_data, seed)

    @Slot(int, float, float, result="QVariantMap")
    def regressionScore(self, seed, slope, intercept):
        return safe(play_lab.regression_score, seed, slope, intercept)

    @Slot(int, result="QVariantMap")
    def kmeansData(self, seed):
        return safe(play_lab.kmeans_data, seed)

    @Slot(int, "QVariantList", result="QVariantMap")
    def kmeansAssign(self, seed, centroids):
        return safe(play_lab.kmeans_assign, seed, centroids)

    @Slot(int, "QVariantList", result="QVariantMap")
    def kmeansUpdate(self, seed, centroids):
        return safe(play_lab.kmeans_update, seed, centroids)

    @Slot(int, int, float, result="QVariantMap")
    def pvalueStudy(self, seed, n, effect):
        return safe(play_lab.pvalue_study, seed, n, effect)

    @Slot(int, int, float, result="QVariantMap")
    def pvalueRepeat(self, seed, n, effect):
        return safe(play_lab.pvalue_repeat, seed, n, effect)

    @Slot(int, int, result="QVariantMap")
    def complexityStudy(self, seed, degree):
        return safe(play_lab.complexity_study, seed, degree)

    @Slot(int, int, result="QVariantMap")
    def clusterCountStudy(self, seed, k):
        return safe(play_lab.cluster_count_study, seed, k)

    @Slot(int, str, int, int, float, result="QVariantMap")
    def nnTrain(self, seed, shape, hidden, epochs, lr):
        return safe(play_lab.nn_train, seed, shape, hidden, epochs, lr)

    @Slot(int, float, float, float, result="QVariantMap")
    def zscoreStudy(self, seed, mean, sd, value):
        return safe(play_lab.zscore_study, seed, mean, sd, value)
