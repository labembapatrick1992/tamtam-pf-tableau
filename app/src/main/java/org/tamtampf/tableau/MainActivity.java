package org.tamtampf.tableau;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import androidx.webkit.WebViewAssetLoader;

import java.io.OutputStream;

/**
 * Affiche le tableau de bord (assets/index.html) dans une WebView.
 * Les fichiers sont servis à l'adresse https://appassets.androidplatform.net/assets/
 * pour que le navigateur intégré garde les réglages (localStorage) et puisse appeler la Google Sheet.
 */
public class MainActivity extends Activity {

    private static final String ACCUEIL = "https://appassets.androidplatform.net/assets/index.html";
    private static final int ENREGISTRER = 41;
    private WebView web;
    private byte[] fichierEnAttente;

    @Override
    protected void onCreate(Bundle etatSauve) {
        super.onCreate(etatSauve);

        final WebViewAssetLoader chargeur = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();

        web = new WebView(this);
        WebSettings reglages = web.getSettings();
        reglages.setJavaScriptEnabled(true);
        reglages.setDomStorageEnabled(true);
        reglages.setAllowFileAccess(false);
        reglages.setAllowContentAccess(false);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView vue, WebResourceRequest requete) {
                return chargeur.shouldInterceptRequest(requete.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView vue, WebResourceRequest requete) {
                Uri adresse = requete.getUrl();
                if ("appassets.androidplatform.net".equals(adresse.getHost())) {
                    return false;
                }
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, adresse));
                } catch (Exception ignoree) {
                    // aucun navigateur disponible
                }
                return true;
            }
        });

        // Bouton « Télécharger le fichier de suivi (xlsx) » : la page passe le fichier déchiffré,
        // le téléphone demande où l'enregistrer (Téléchargements par défaut). Aucune permission nécessaire.
        web.addJavascriptInterface(new Pont(), "TTPF_ANDROID");

        setContentView(web);
        if (etatSauve != null) {
            web.restoreState(etatSauve);
        } else {
            web.loadUrl(ACCUEIL);
        }
    }

    private class Pont {
        @JavascriptInterface
        public void enregistrer(final String nom, final String type, final String base64) {
            final byte[] octets = Base64.decode(base64, Base64.DEFAULT);
            runOnUiThread(() -> {
                fichierEnAttente = octets;
                Intent choix = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                choix.addCategory(Intent.CATEGORY_OPENABLE);
                choix.setType(type);
                choix.putExtra(Intent.EXTRA_TITLE, nom);
                try {
                    startActivityForResult(choix, ENREGISTRER);
                } catch (Exception e) {
                    fichierEnAttente = null;
                    web.evaluateJavascript("window.ttpfFichierEnregistre&&ttpfFichierEnregistre(false)", null);
                }
            });
        }
    }

    @Override
    protected void onActivityResult(int code, int resultat, Intent donnees) {
        super.onActivityResult(code, resultat, donnees);
        if (code != ENREGISTRER) {
            return;
        }
        boolean ok = false;
        if (resultat == RESULT_OK && donnees != null && donnees.getData() != null && fichierEnAttente != null) {
            try (OutputStream sortie = getContentResolver().openOutputStream(donnees.getData(), "wt")) {
                if (sortie != null) {
                    sortie.write(fichierEnAttente);
                    ok = true;
                }
            } catch (Exception ignoree) {
                ok = false;
            }
        }
        fichierEnAttente = null;
        web.evaluateJavascript("window.ttpfFichierEnregistre&&ttpfFichierEnregistre(" + ok + ")", null);
    }

    @Override
    protected void onSaveInstanceState(Bundle sortie) {
        super.onSaveInstanceState(sortie);
        web.saveState(sortie);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
