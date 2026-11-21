import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../../core/secure_screen.dart';
import '../../widgets/common.dart';

/// The Account Aggregator's own consent screen (spec §5.4), inside the app. When the AA sends the user back to
/// the app's redirect URL (`saathi://...`), the page closes and the consent list refreshes.
class ConsentWebViewPage extends StatefulWidget {
  const ConsentWebViewPage({super.key, required this.url});

  final String url;

  @override
  State<ConsentWebViewPage> createState() => _ConsentWebViewPageState();
}

class _ConsentWebViewPageState extends State<ConsentWebViewPage> {
  late final WebViewController _controller;
  int _progress = 0;

  @override
  void initState() {
    super.initState();
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setNavigationDelegate(
        NavigationDelegate(
          onProgress: (progress) {
            if (mounted) setState(() => _progress = progress);
          },
          onNavigationRequest: (request) {
            if (Uri.tryParse(request.url)?.scheme == 'saathi') {
              if (mounted) context.pop(true);
              return NavigationDecision.prevent;
            }
            return NavigationDecision.navigate;
          },
        ),
      )
      ..loadRequest(Uri.parse(widget.url));
  }

  @override
  Widget build(BuildContext context) => SecureScreen(
    child: Scaffold(
      appBar: AppBar(
        title: Text(context.l10n.approveOnAa),
        leading: CloseButton(onPressed: () => context.pop(false)),
        bottom: _progress < 100
            ? PreferredSize(
                preferredSize: const Size.fromHeight(3),
                child: LinearProgressIndicator(value: _progress / 100),
              )
            : null,
      ),
      body: WebViewWidget(controller: _controller),
    ),
  );
}
