package lat.ttr.zuapi;

import android.Manifest;
import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.view.View;
import android.webkit.MimeTypeMap;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.util.LinkedHashSet;
import java.util.Set;

/** Ventana propia para zuapi.ttr.lat: elegir archivos, descargar resultados y avisar sin internet. */
public class MainActivity extends Activity {
    private static final String APP_URL = "https://zuapi.ttr.lat/";
    private static final String APP_HOST = "zuapi.ttr.lat";
    private static final int REQUEST_FILES = 1;
    private static final int REQUEST_STORAGE = 2;

    private WebView web;
    private View offline;
    private boolean loadFailed;
    private ValueCallback<Uri[]> pendingFiles;
    private DownloadManager.Request pendingDownload;
    private String pendingDownloadName;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        setContentView(R.layout.activity_main);
        web = findViewById(R.id.web);
        offline = findViewById(R.id.offline);
        findViewById(R.id.retry).setOnClickListener(view -> web.reload());

        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        // La web reconoce este sufijo y oculta la seccion de descargas.
        settings.setUserAgentString(
                settings.getUserAgentString() + " ZuapiApp/" + BuildConfig.VERSION_NAME);

        web.setWebViewClient(new Client());
        web.setWebChromeClient(new FilePicker());
        web.setDownloadListener((url, userAgent, disposition, mimeType, length) ->
                download(url, userAgent, disposition, mimeType));

        if (state == null || web.restoreState(state) == null) {
            web.loadUrl(APP_URL);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        web.saveState(state);
    }

    @Override
    protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        if (web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    private class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri url = request.getUrl();
            if ("https".equals(url.getScheme()) && APP_HOST.equals(url.getHost())) {
                return false;
            }
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, url));
            } catch (ActivityNotFoundException ignored) {
                // Ninguna app abre ese enlace: no hay nada que hacer.
            }
            return true;
        }

        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap icon) {
            loadFailed = false;
        }

        @Override
        public void onReceivedError(
                WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) {
                loadFailed = true;
                offline.setVisibility(View.VISIBLE);
            }
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (!loadFailed) {
                offline.setVisibility(View.GONE);
            }
        }
    }

    private class FilePicker extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(
                WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            finishFilePick(null);
            pendingFiles = callback;

            Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("*/*");
            String[] types = mimeTypes(params.getAcceptTypes());
            if (types.length > 0) {
                intent.putExtra(Intent.EXTRA_MIME_TYPES, types);
            }
            intent.putExtra(
                    Intent.EXTRA_ALLOW_MULTIPLE,
                    params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
            try {
                startActivityForResult(intent, REQUEST_FILES);
            } catch (ActivityNotFoundException error) {
                finishFilePick(null);
                toast(getString(R.string.no_file_picker));
            }
            return true;
        }
    }

    /** Traduce "accept" (".pdf,.docx" o "image/png") a tipos MIME; vacio si alguno no se conoce. */
    private static String[] mimeTypes(String[] accept) {
        Set<String> types = new LinkedHashSet<>();
        for (String group : accept) {
            for (String raw : group.split(",")) {
                String item = raw.trim().toLowerCase(java.util.Locale.ROOT);
                if (item.isEmpty()) {
                    continue;
                }
                String type = item.startsWith(".")
                        ? MimeTypeMap.getSingleton().getMimeTypeFromExtension(item.substring(1))
                        : item;
                if (type == null) {
                    return new String[0];
                }
                types.add(type);
            }
        }
        return types.toArray(new String[0]);
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != REQUEST_FILES) {
            return;
        }
        Uri[] files = null;
        if (result == RESULT_OK && data != null) {
            if (data.getClipData() != null) {
                files = new Uri[data.getClipData().getItemCount()];
                for (int i = 0; i < files.length; i++) {
                    files[i] = data.getClipData().getItemAt(i).getUri();
                }
            } else if (data.getData() != null) {
                files = new Uri[] {data.getData()};
            }
        }
        finishFilePick(files);
    }

    private void finishFilePick(Uri[] files) {
        if (pendingFiles != null) {
            pendingFiles.onReceiveValue(files);
            pendingFiles = null;
        }
    }

    private void download(String url, String userAgent, String disposition, String mimeType) {
        if (!URLUtil.isHttpsUrl(url)) {
            toast(getString(R.string.download_failed));
            return;
        }
        String name = URLUtil.guessFileName(url, disposition, mimeType);
        DownloadManager.Request request = new DownloadManager.Request(Uri.parse(url));
        request.setTitle(name);
        request.setMimeType(mimeType);
        request.addRequestHeader("User-Agent", userAgent);
        request.setNotificationVisibility(
                DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);

        pendingDownload = request;
        pendingDownloadName = name;
        if (Build.VERSION.SDK_INT <= Build.VERSION_CODES.P
                && checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
                        != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(
                    new String[] {Manifest.permission.WRITE_EXTERNAL_STORAGE}, REQUEST_STORAGE);
            return;
        }
        startPendingDownload();
    }

    @Override
    public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request, permissions, results);
        if (request != REQUEST_STORAGE) {
            return;
        }
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
            startPendingDownload();
        } else {
            pendingDownload = null;
            toast(getString(R.string.download_failed));
        }
    }

    private void startPendingDownload() {
        if (pendingDownload == null) {
            return;
        }
        try {
            pendingDownload.setDestinationInExternalPublicDir(
                    Environment.DIRECTORY_DOWNLOADS, pendingDownloadName);
            getSystemService(DownloadManager.class).enqueue(pendingDownload);
            toast(getString(R.string.download_started, pendingDownloadName));
        } catch (RuntimeException error) {
            toast(getString(R.string.download_failed));
        }
        pendingDownload = null;
    }

    private void toast(String text) {
        Toast.makeText(this, text, Toast.LENGTH_LONG).show();
    }
}
