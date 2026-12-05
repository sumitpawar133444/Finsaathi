import '../core/live_voice.dart';
import '../core/secure_store.dart';
import 'dio_api.dart';
import 'saathi_api.dart';

/// The signed-in user's access token for the voice gateway, renewed through the API like any API call would be.
class TokenVoiceAuth implements VoiceAuth {
  const TokenVoiceAuth(this._tokens, this._api);

  final TokenStore _tokens;
  final SaathiApi _api;

  @override
  Future<String?> accessToken() async {
    final token = await _tokens.accessToken();
    final left = token == null ? null : secondsUntilExpiry(token, DateTime.now());
    if (token != null && (left == null || left > 30)) return token;
    return await refresh() ? _tokens.accessToken() : null;
  }

  @override
  Future<bool> refresh() async {
    final api = _api;
    return api is DioSaathiApi && await api.refreshSession();
  }
}
