import 'dart:convert';

import 'package:web_socket_channel/io.dart';

import '../core/config.dart';
import '../core/pinning.dart';
import '../core/secure_store.dart';
import 'models.dart';

/// The server closed the live timeline. 4401: sign in again; 4404: the case is not (or no longer) visible.
class CaseStreamClosed implements Exception {
  const CaseStreamClosed(this.code);

  final int? code;

  bool get forbidden => code == 4404;
}

/// `WS /ws/cases/{id}`: the case as it is now, then again after every change.
abstract interface class CaseStreamClient {
  Stream<CaseView> watch(String caseId);
}

class WebSocketCaseStream implements CaseStreamClient {
  const WebSocketCaseStream(this._config, this._tokens);

  final AppConfig _config;
  final TokenStore _tokens;

  @override
  Stream<CaseView> watch(String caseId) async* {
    final token = await _tokens.accessToken();
    final channel = IOWebSocketChannel.connect(
      _config.webSocketUri('/ws/cases/$caseId'),
      headers: {'Authorization': ?(token == null ? null : 'Bearer $token')},
      pingInterval: const Duration(seconds: 20),
      connectTimeout: const Duration(seconds: 10),
      customClient: pinnedHttpClient(_config.certPins),
    );
    try {
      await for (final message in channel.stream) {
        final json = jsonDecode(message as String);
        if (json is Map && json['type'] == 'case') {
          yield CaseView.fromJson(Map<String, dynamic>.from(json['case'] as Map));
        }
      }
    } finally {
      await channel.sink.close();
    }
    throw CaseStreamClosed(channel.closeCode);
  }
}
