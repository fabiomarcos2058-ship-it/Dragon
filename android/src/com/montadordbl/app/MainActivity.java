// Montador de times DBL para Android.
// Abre o catálogo (a mesma página do app do PC) numa WebView.
// Ao abrir, baixa do GitHub só os arquivos do catálogo que mudaram, conferindo o sha256,
// igual ao MontadorDBL.exe. Sem internet, abre o que já tem.
package com.montadordbl.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.AssetManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

public class MainActivity extends Activity {
    static final String REPO = "https://raw.githubusercontent.com/fabiomarcos2058-ship-it/Dragon/main/";
    static final String APK_URL = "https://github.com/fabiomarcos2058-ship-it/Dragon/raw/main/android/MontadorDBL.apk";
    // Endereço falso: a página é servida por shouldInterceptRequest a partir da pasta do app,
    // assim ela tem uma origem https de verdade (localStorage funciona sempre).
    static final String HOST = "montador.local";

    WebView web;
    TextView status;
    File cat;
    final Handler ui = new Handler(Looper.getMainLooper());
    String apkNovo = null;
    String appAtualizado = null;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().setStatusBarColor(Color.parseColor("#15171e"));
        cat = new File(getFilesDir(), "catalogo");

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#14161d"));
        web = new WebView(this);
        web.setVisibility(View.INVISIBLE);
        web.setBackgroundColor(Color.parseColor("#14161d"));
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        status = new TextView(this);
        status.setTextColor(Color.parseColor("#ffd34d"));
        status.setTextSize(18);
        status.setGravity(Gravity.CENTER);
        status.setText("Abrindo o Montador…");
        root.addView(status, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.setWebViewClient(new Cliente());

        new Thread(() -> {
            try { instalarEmbutido(); } catch (Exception e) { }
            atualizar();
            escreverAviso();
            ui.post(this::abrir);
        }).start();
    }

    void abrir() {
        status.setVisibility(View.GONE);
        web.setVisibility(View.VISIBLE);
        web.loadUrl("https://" + HOST + "/index.html");
        if (apkNovo != null) {
            new AlertDialog.Builder(this)
                .setTitle("Nova versão do app")
                .setMessage("Saiu uma versão nova do Montador para celular. Quer baixar agora? Depois é só abrir o arquivo baixado para instalar por cima.")
                .setPositiveButton("Baixar", (d, w) -> startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(APK_URL))))
                .setNegativeButton("Depois", null)
                .show();
        }
    }

    void progresso(String t) { ui.post(() -> status.setText(t)); }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        // Fecha a janela aberta na página (escolher personagem); se não houver, sai.
        web.evaluateJavascript("(function(){var d=document.querySelector('dialog[open]');if(d){d.close();return 1}return 0})()",
            r -> { if (!"1".equals(r)) finish(); });
    }

    // ---------------- servir a página ----------------

    class Cliente extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (!HOST.equals(u.getHost())) return null;
            String p = u.getPath() == null ? "" : u.getPath().replaceFirst("^/+", "");
            if (p.isEmpty()) p = "index.html";
            File f = new File(cat, p);
            try {
                if (!f.getCanonicalPath().startsWith(cat.getCanonicalPath() + File.separator) || !f.isFile())
                    return erro404();
                byte[] dados = ler(new FileInputStream(f));
                if (p.equals("index.html"))
                    dados = new String(dados, StandardCharsets.UTF_8).replace("Salvo neste PC", "Salvo neste celular")
                        .getBytes(StandardCharsets.UTF_8);
                WebResourceResponse r = new WebResourceResponse(tipo(p), "utf-8", new ByteArrayInputStream(dados));
                Map<String, String> h = new HashMap<>();
                h.put("Cache-Control", "no-cache");
                r.setResponseHeaders(h);
                return r;
            } catch (Exception e) {
                return erro404();
            }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
            if (HOST.equals(req.getUrl().getHost())) return false;
            try { startActivity(new Intent(Intent.ACTION_VIEW, req.getUrl())); } catch (Exception e) { }
            return true;
        }
    }

    static WebResourceResponse erro404() {
        WebResourceResponse r = new WebResourceResponse("text/plain", "utf-8", new ByteArrayInputStream(new byte[0]));
        r.setStatusCodeAndReasonPhrase(404, "Not Found");
        return r;
    }

    static String tipo(String p) {
        String e = p.substring(p.lastIndexOf('.') + 1).toLowerCase();
        switch (e) {
            case "html": return "text/html";
            case "js": return "application/javascript";
            case "json": return "application/json";
            case "css": return "text/css";
            case "webp": return "image/webp";
            case "png": return "image/png";
            case "jpg": case "jpeg": return "image/jpeg";
            case "svg": return "image/svg+xml";
            default: return "application/octet-stream";
        }
    }

    // ---------------- catálogo embutido no APK ----------------

    // Só usa o catálogo que vem dentro do APK se ele for mais novo que o que já está no celular.
    void instalarEmbutido() throws Exception {
        AssetManager am = getAssets();
        JSONObject emb = new JSONObject(new String(ler(am.open("catalogo/manifest.json")), StandardCharsets.UTF_8));
        File local = new File(cat, "manifest.json");
        String gLocal = local.isFile() ? json(local).optString("gerado", "") : "";
        if (emb.optString("gerado", "").compareTo(gLocal) <= 0) return;
        progresso("Preparando o catálogo…");
        File tmp = new File(getFilesDir(), "_catalogo_novo");
        apagar(tmp);
        copiarAssets(am, "catalogo", tmp);
        apagar(cat);
        if (!tmp.renameTo(cat)) throw new Exception("não consegui trocar o catálogo");
    }

    void copiarAssets(AssetManager am, String de, File para) throws Exception {
        String[] itens = am.list(de);
        if (itens == null || itens.length == 0) {
            para.getParentFile().mkdirs();
            gravar(para, ler(am.open(de)));
            return;
        }
        para.mkdirs();
        for (String i : itens) copiarAssets(am, de + "/" + i, new File(para, i));
    }

    // ---------------- atualização ----------------

    // Baixa só o que mudou. Se qualquer coisa falhar, o catálogo antigo fica como está.
    void atualizar() {
        String textoRemoto;
        try {
            progresso("Procurando atualização…");
            textoRemoto = new String(baixar(REPO + "catalogo/manifest.json?t=" + System.currentTimeMillis(), 6000), StandardCharsets.UTF_8);
        } catch (Exception e) { return; } // sem internet: abre o que tem
        File tmp = new File(getFilesDir(), "_baixando");
        try {
            JSONObject remoto = new JSONObject(textoRemoto);
            JSONObject apk = remoto.optJSONObject("apk");
            if (apk != null && apk.optInt("versao", 0) > BuildConfig.VERSAO) apkNovo = apk.optString("versao");

            File arqLocal = new File(cat, "manifest.json");
            JSONObject local = arqLocal.isFile() ? json(arqLocal) : new JSONObject();
            String vLocal = local.optString("versao", "");
            if (!vLocal.isEmpty() && vLocal.equals(remoto.optString("versao"))) return;

            JSONObject arquivos = remoto.getJSONObject("arquivos");
            List<String> mudar = new ArrayList<>();
            for (Iterator<String> it = arquivos.keys(); it.hasNext(); ) {
                String k = it.next();
                File f = new File(cat, k);
                if (!f.isFile() || !sha256(ler(new FileInputStream(f))).equals(arquivos.getString(k))) mudar.add(k);
            }
            apagar(tmp);
            for (int i = 0; i < mudar.size(); i++) {
                String k = mudar.get(i);
                progresso("Atualizando o catálogo… " + (i + 1) + " de " + mudar.size());
                byte[] b = baixar(REPO + "catalogo/" + Uri.encode(k, "/"), 30000);
                if (!sha256(b).equals(arquivos.getString(k))) throw new Exception("arquivo corrompido: " + k);
                gravar(new File(tmp, k), b);
            }
            // Tudo baixado e conferido: agora troca.
            for (String k : mudar) {
                File destino = new File(cat, k);
                destino.getParentFile().mkdirs();
                destino.delete();
                if (!new File(tmp, k).renameTo(destino)) throw new Exception("não consegui trocar " + k);
            }
            limparSobras(cat, cat, arquivos);
            gravar(arqLocal, textoRemoto.getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) {
        } finally {
            apagar(tmp);
        }
    }

    void limparSobras(File base, File dir, JSONObject arquivos) {
        File[] fs = dir.listFiles();
        if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { limparSobras(base, f, arquivos); continue; }
            String rel = f.getAbsolutePath().substring(base.getAbsolutePath().length() + 1).replace('\\', '/');
            if (!rel.equals("manifest.json") && !rel.equals("aviso.js") && !arquivos.has(rel)) f.delete();
        }
    }

    // aviso.js: a página lê para mostrar as novidades e saber onde conferir atualizações.
    void escreverAviso() {
        try {
            File arq = new File(cat, "manifest.json");
            JSONObject m = arq.isFile() ? json(arq) : new JSONObject();
            JSONObject a = new JSONObject();
            a.put("versao", m.optString("versao", ""));
            a.put("texto", m.optString("novidades", ""));
            a.put("remoto", REPO + "catalogo/manifest.json");
            a.put("base", m.optString("versao", ""));
            gravar(new File(cat, "aviso.js"), ("window.__DBL_AVISO=" + a + ";\n").getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) { }
    }

    // ---------------- utilidades ----------------

    static byte[] baixar(String url, int timeoutMs) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(timeoutMs);
        c.setReadTimeout(timeoutMs);
        c.setRequestProperty("User-Agent", "MontadorDBL-Android/" + BuildConfig.VERSAO);
        try {
            if (c.getResponseCode() != 200) throw new Exception("HTTP " + c.getResponseCode());
            return ler(c.getInputStream());
        } finally {
            c.disconnect();
        }
    }

    static byte[] ler(InputStream in) throws Exception {
        try (InputStream i = in; ByteArrayOutputStream o = new ByteArrayOutputStream()) {
            byte[] buf = new byte[65536];
            int n;
            while ((n = i.read(buf)) > 0) o.write(buf, 0, n);
            return o.toByteArray();
        }
    }

    static void gravar(File f, byte[] b) throws Exception {
        f.getParentFile().mkdirs();
        try (OutputStream o = new FileOutputStream(f)) { o.write(b); }
    }

    static JSONObject json(File f) throws Exception {
        return new JSONObject(new String(ler(new FileInputStream(f)), StandardCharsets.UTF_8));
    }

    static String sha256(byte[] b) throws Exception {
        byte[] h = MessageDigest.getInstance("SHA-256").digest(b);
        StringBuilder s = new StringBuilder();
        for (byte x : h) s.append(String.format("%02x", x));
        return s.toString();
    }

    static void apagar(File f) {
        if (f.isDirectory()) { File[] fs = f.listFiles(); if (fs != null) for (File x : fs) apagar(x); }
        f.delete();
    }
}
