import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'coach_widgets.dart';
import 'statements_page.dart' show ImportSummary;

/// Sender for a pasted SMS whose block doesn't start with its DLT sender ID: the server then finds the bank from the
/// text alone (every bank's templates, then the generic ones).
const pastedSmsSender = 'PASTED';

final _blankLine = RegExp(r'\n\s*\n');
final _senderLine = RegExp(r'^[A-Z]{2}-[A-Z0-9]{5,8}(-[A-Z])?$');

/// Pasted text as one SMS per block (blocks are separated by an empty line). A block whose first line is a sender
/// ID such as "VM-HDFCBK" sends it as the sender. Every SMS is stamped [receivedAt] (the time of pasting): the
/// server uses the date written in the SMS when there is one.
List<SmsIn> splitPastedSms(String text, DateTime receivedAt) => [
  for (final block in text.replaceAll('\r\n', '\n').split(_blankLine))
    if (block.trim() case final trimmed when trimmed.isNotEmpty) _sms(trimmed, receivedAt),
];

SmsIn _sms(String block, DateTime receivedAt) {
  final lines = block.split('\n');
  final first = lines.first.trim();
  if (lines.length > 1 && _senderLine.hasMatch(first)) {
    return SmsIn(sender: first, body: lines.skip(1).join('\n').trim(), receivedAt: receivedAt);
  }
  return SmsIn(sender: pastedSmsSender, body: block, receivedAt: receivedAt);
}

/// Bank transaction SMS pasted or shared into FinSaathi (Coach C3), under the statement upload consent. Android's
/// automatic SMS reading is not built: Google Play allows READ_SMS only with a declared exception.
class SmsImportPage extends ConsumerStatefulWidget {
  const SmsImportPage({super.key, this.initialText});

  /// Text shared to the app, e.g. from the Messages app.
  final String? initialText;

  @override
  ConsumerState<SmsImportPage> createState() => _SmsImportPageState();
}

class _SmsImportPageState extends ConsumerState<SmsImportPage> {
  late final _text = TextEditingController(text: widget.initialText ?? '');
  bool _agreed = false;
  bool _busy = false;
  int? _sent;
  StatementImport? _summary;
  String? _error;

  @override
  void initState() {
    super.initState();
    _text.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _submit(List<SmsIn> messages) async {
    setState(() {
      _busy = true;
      _error = null;
      _summary = null;
    });
    try {
      final result = await ref.read(apiProvider).importSms(messages, agree: _agreed);
      if (!mounted) return;
      setState(() {
        _summary = result;
        _sent = messages.length;
      });
      _text.clear();
      ref
        ..invalidate(importsProvider)
        ..invalidate(insightsProvider)
        ..invalidate(subscriptionsProvider);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachSmsTitle)),
      body: AsyncView<ImportList>(
        value: ref.watch(importsProvider),
        onRetry: () => ref.invalidate(importsProvider),
        builder: (list) {
          final messages = splitPastedSms(_text.text, ref.read(clockProvider)());
          final max = list.smsMaxMessages;
          final tooMany = max != null && messages.length > max;
          final ready = _agreed && !_busy && messages.isNotEmpty && !tooMany;
          return ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              SaathiCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(l10n.coachSmsIntro),
                    const SizedBox(height: SaathiSpace.m),
                    TextField(
                      controller: _text,
                      enabled: !_busy,
                      minLines: 5,
                      maxLines: 10,
                      keyboardType: TextInputType.multiline,
                      autocorrect: false,
                      enableSuggestions: false,
                      decoration: InputDecoration(hintText: l10n.coachSmsHint, border: const OutlineInputBorder()),
                    ),
                    const SizedBox(height: SaathiSpace.xs),
                    Text(l10n.coachSmsCount(messages.length), style: muted),
                    if (tooMany) Text(l10n.coachSmsTooMany(max), style: const TextStyle(color: SaathiColors.redInk)),
                    if (list.consentText.isNotEmpty) ...[
                      const SizedBox(height: SaathiSpace.s),
                      Text(list.consentText, style: const TextStyle(color: SaathiColors.muted)),
                    ],
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      value: _agreed,
                      title: Text(l10n.coachSmsConsent),
                      onChanged: _busy ? null : (on) => setState(() => _agreed = on ?? false),
                    ),
                    FilledButton.icon(
                      onPressed: ready ? () => _submit(messages) : null,
                      icon: const Icon(Icons.sms_outlined),
                      label: Text(l10n.coachSmsSubmit),
                    ),
                    if (_busy) ...[const SizedBox(height: SaathiSpace.m), const LinearProgressIndicator()],
                    if (_error case final error?) ...[
                      const SizedBox(height: SaathiSpace.m),
                      Text(error, style: const TextStyle(color: SaathiColors.redInk)),
                    ],
                    const SizedBox(height: SaathiSpace.m),
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.info_outline, size: 18, color: SaathiColors.muted),
                        const SizedBox(width: SaathiSpace.s),
                        Expanded(child: Text(l10n.coachSmsAutoNote, style: muted)),
                      ],
                    ),
                  ],
                ),
              ),
              if (_summary case final summary?)
                ImportSummary(
                  upload: summary,
                  leading: [if (_sent case final sent?) CoachLine(l10n.coachSmsSent, '$sent')],
                ),
            ],
          );
        },
      ),
    );
  }
}
