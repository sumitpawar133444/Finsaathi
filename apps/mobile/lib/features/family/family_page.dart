import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';

String scopeLabel(BuildContext context, String scope) {
  final l10n = context.l10n;
  return switch (scope) {
    'view_policy' => l10n.scope_view_policy,
    'raise_claim' => l10n.scope_raise_claim,
    'track_case' => l10n.scope_track_case,
    'view_accounts' => l10n.scope_view_accounts,
    _ => scope,
  };
}

/// Family Circle (spec §6.3): who can help you and with what, and whom you can help.
class FamilyPage extends ConsumerStatefulWidget {
  const FamilyPage({super.key});

  @override
  ConsumerState<FamilyPage> createState() => _FamilyPageState();
}

class _FamilyPageState extends ConsumerState<FamilyPage> {
  bool _busy = false;

  Future<void> _run(Future<void> Function() action, {String? success}) async {
    setState(() => _busy = true);
    try {
      await action();
      if (success != null && mounted) showMessage(context, success);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      ref.invalidate(familyProvider);
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _accept(FamilyMember member) async {
    final l10n = context.l10n;
    final code = await promptForText(
      context,
      title: l10n.enterCodeFromPhone,
      confirmLabel: l10n.acceptWithCode,
      keyboardType: TextInputType.number,
      maxLength: 6,
    );
    if (code == null || code.isEmpty) return;
    await _run(() => ref.read(apiProvider).acceptInvite(member.id, code));
  }

  Future<void> _remove(FamilyMember member) async {
    final l10n = context.l10n;
    final ok = await confirmDialog(
      context,
      message: l10n.removeConfirm(member.name ?? member.relation),
      confirmLabel: l10n.removeMember,
    );
    if (ok) await _run(() => ref.read(apiProvider).removeMember(member.id));
  }

  Future<void> _askToJoin() async {
    final request = await showModalBottomSheet<_JoinRequest>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => const _JoinSheet(),
    );
    if (request == null || !mounted) return;
    await _run(
      () => ref
          .read(apiProvider)
          .requestToJoin(ownerPhone: '+91${request.phone}', relation: request.relation, ownerAlias: request.alias),
      success: context.l10n.requestSent,
    );
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final now = ref.watch(clockProvider)();
    return Scaffold(
      appBar: AppBar(title: Text(l10n.familyTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(familyProvider.future),
        child: AsyncView<FamilyOverview>(
          value: ref.watch(familyProvider),
          onRetry: () => ref.invalidate(familyProvider),
          builder: (family) => ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              SectionTitle(l10n.myCircle),
              if (family.members.isEmpty) Text(l10n.noOneYet),
              for (final member in family.members)
                _MemberCard(
                  member: member,
                  now: now,
                  busy: _busy,
                  onScope: (scope, on) => _run(() => ref.read(apiProvider).setScopes(member.id, {scope: on})),
                  onAccept: () => _accept(member),
                  onRemove: () => _remove(member),
                ),
              Padding(
                padding: const EdgeInsets.symmetric(vertical: SaathiSpace.s),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.shield_outlined, color: SaathiColors.green),
                    const SizedBox(width: SaathiSpace.s),
                    Expanded(child: Text(l10n.neverMoveMoney)),
                  ],
                ),
              ),
              SectionTitle(l10n.memberOf),
              if (family.memberOf.isEmpty) Text(l10n.noOneYet),
              for (final row in family.memberOf)
                Padding(
                  padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                  child: SaathiCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(row.ownerLabel, style: const TextStyle(fontWeight: FontWeight.w700)),
                        if (row.isInvited)
                          Text(l10n.waitingToAccept, style: const TextStyle(color: SaathiColors.amber)),
                        Wrap(
                          spacing: SaathiSpace.xs,
                          children: [
                            for (final grant in row.scopes.where((grant) => row.hasScope(grant.scope, now)))
                              Chip(label: Text(scopeLabel(context, grant.scope)), side: BorderSide.none),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              const SizedBox(height: SaathiSpace.l),
              OutlinedButton.icon(
                onPressed: _busy ? null : _askToJoin,
                icon: const Icon(Icons.group_add_outlined),
                label: Text(l10n.askToJoin),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _MemberCard extends StatelessWidget {
  const _MemberCard({
    required this.member,
    required this.now,
    required this.busy,
    required this.onScope,
    required this.onAccept,
    required this.onRemove,
  });

  final FamilyMember member;
  final DateTime now;
  final bool busy;
  final void Function(String scope, bool on) onScope;
  final VoidCallback onAccept;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${member.name ?? ''} · ${member.relation}',
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                TextButton(
                  onPressed: busy ? null : onRemove,
                  style: TextButton.styleFrom(foregroundColor: SaathiColors.red),
                  child: Text(l10n.removeMember),
                ),
              ],
            ),
            if (member.isInvited) ...[
              Text(l10n.waitingToAccept, style: const TextStyle(color: SaathiColors.amber)),
              FilledButton(onPressed: busy ? null : onAccept, child: Text(l10n.acceptWithCode)),
            ] else
              for (final scope in grantableScopes)
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(scopeLabel(context, scope)),
                  value: member.hasScope(scope, now),
                  onChanged: busy || !member.isActive ? null : (on) => onScope(scope, on),
                ),
          ],
        ),
      ),
    );
  }
}

class _JoinRequest {
  const _JoinRequest(this.phone, this.relation, this.alias);

  final String phone;
  final String relation;
  final String? alias;
}

class _JoinSheet extends StatefulWidget {
  const _JoinSheet();

  @override
  State<_JoinSheet> createState() => _JoinSheetState();
}

class _JoinSheetState extends State<_JoinSheet> {
  final _form = GlobalKey<FormState>();
  final _phone = TextEditingController();
  final _relation = TextEditingController();
  final _alias = TextEditingController();

  @override
  void dispose() {
    _phone.dispose();
    _relation.dispose();
    _alias.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Padding(
      padding: EdgeInsets.fromLTRB(
        SaathiSpace.l,
        0,
        SaathiSpace.l,
        MediaQuery.viewInsetsOf(context).bottom + SaathiSpace.l,
      ),
      child: Form(
        key: _form,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(l10n.askToJoin, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: SaathiSpace.l),
            TextFormField(
              controller: _phone,
              keyboardType: TextInputType.phone,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(10)],
              decoration: InputDecoration(prefixText: '+91 ', labelText: l10n.ownerPhone),
              validator: (value) => (value ?? '').length == 10 ? null : l10n.phoneInvalid,
            ),
            const SizedBox(height: SaathiSpace.m),
            TextFormField(
              controller: _relation,
              decoration: InputDecoration(labelText: l10n.relationLabel),
              validator: (value) => (value ?? '').trim().length < 2 ? l10n.fieldRequired : null,
            ),
            const SizedBox(height: SaathiSpace.m),
            TextFormField(
              controller: _alias,
              decoration: InputDecoration(labelText: l10n.aliasLabel),
            ),
            const SizedBox(height: SaathiSpace.l),
            FilledButton(
              onPressed: () {
                if (!_form.currentState!.validate()) return;
                final alias = _alias.text.trim();
                Navigator.of(context)
                    .pop(_JoinRequest(_phone.text, _relation.text.trim(), alias.isEmpty ? null : alias));
              },
              child: Text(l10n.sendRequest),
            ),
          ],
        ),
      ),
    );
  }
}
