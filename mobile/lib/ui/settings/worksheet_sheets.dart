import 'package:material_ui/material_ui.dart';

import '../../core/abn.dart';
import '../../core/rules.dart';
import '../../data/app_controller.dart';
import '../../data/platform/fs.dart';
import '../../data/qbs_database.dart';
import '../import_export.dart';
import '../exporters.dart';
import '../theme/app_theme.dart';
import '../widgets/common.dart';
import '../setup/worksheet_setup_page.dart';

/// Tappable business-name header used on BAS, Records and Reports. Tapping it
/// opens the same worksheet picker everywhere.
class WorksheetTitle extends StatelessWidget {
  final AppController controller;
  final String subtitle;

  const WorksheetTitle(
    this.controller, {
    super.key,
    required this.subtitle,
  });

  @override
  Widget build(BuildContext context) {
    final ws = controller.worksheet;
    if (ws == null) return const SizedBox.shrink();
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: () => showWorksheetPicker(context, controller),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Flexible(
                  child: Text(
                    ws.businessName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: context.text.titleMedium!.copyWith(
                      fontSize: 15.5,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
                const Padding(
                  padding: EdgeInsets.only(left: 2),
                  child: Icon(Icons.expand_more, size: 17),
                ),
              ],
            ),
            const SizedBox(height: 1),
            Text(
              subtitle,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: context.text.bodySmall!.copyWith(fontSize: 10.8),
            ),
          ],
        ),
      ),
    );
  }
}

Future<void> showWorksheetPicker(
  BuildContext context,
  AppController controller,
) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => AnimatedBuilder(
      animation: controller,
      builder: (ctx, _) {
        final worksheets = controller.worksheets;
        return SheetBody(
          children: [
            SheetHeader(
              'Worksheets',
              subtitle:
                  '${worksheets.length} in ${controller.database?.fileName ?? 'this file'}',
            ),
            for (final ws in worksheets)
              _WorksheetTile(
                ws: ws,
                selected: ws.basName == controller.worksheet?.basName,
                controller: controller,
                onTap: () {
                  controller.openWorksheet(ws);
                  Navigator.of(ctx).pop();
                },
              ),
            const SizedBox(height: 8),
            FilledButton.icon(
              onPressed: () {
                Navigator.of(ctx).pop();
                openNewWorksheetPage(context, controller);
              },
              icon: const Icon(Icons.add, size: 19),
              label: const Text('New worksheet'),
            ),
            const SizedBox(height: 8),
            OutlinedButton.icon(
              onPressed: () async {
                Navigator.of(ctx).pop();
                await _import(context, controller);
              },
              icon: const Icon(Icons.file_open_outlined, size: 18),
              label: const Text('Import a .qbs file'),
            ),
            const SizedBox(height: 8),
            TextButton.icon(
              onPressed: () {
                Navigator.of(ctx).pop();
                showDataFilesSheet(context, controller);
              },
              icon: const Icon(Icons.folder_outlined, size: 18),
              label: Text(
                'Data files (${controller.dataFiles().length})',
              ),
            ),
          ],
        );
      },
    ),
  );
}

class _WorksheetTile extends StatelessWidget {
  final Worksheet ws;
  final bool selected;
  final AppController controller;
  final VoidCallback onTap;

  const _WorksheetTile({
    required this.ws,
    required this.selected,
    required this.controller,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Material(
        color: selected
            ? scheme.primary.withValues(alpha: context.isDark ? 0.2 : 0.1)
            : context.tint.sunken,
        borderRadius: BorderRadius.circular(14),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(14),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(13, 11, 6, 11),
            child: Row(
              children: [
                Icon(
                  selected ? Icons.check_circle : Icons.receipt_long_outlined,
                  size: 21,
                  color: selected ? scheme.primary : scheme.onSurfaceVariant,
                ),
                const SizedBox(width: 11),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        ws.businessName,
                        style: context.text.bodyMedium!.copyWith(
                          fontWeight: FontWeight.w700,
                          fontSize: 13.5,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'FY ${ws.fy}  ·  ${abnLine(ws)}',
                        style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                      ),
                    ],
                  ),
                ),
                PopupMenuButton<String>(
                  icon: const Icon(Icons.more_horiz, size: 20),
                  padding: EdgeInsets.zero,
                  onSelected: (value) async {
                    if (value == 'duplicate') {
                      try {
                        controller.duplicateWorksheet(ws);
                        if (context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(
                                content: Text(
                                    'Created FY ${fyLabel(ws.taxYear + 1)} worksheet')),
                          );
                        }
                      } catch (error) {
                        if (context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(content: Text(error.toString())),
                          );
                        }
                      }
                    } else if (value == 'delete') {
                      final ok = await showConfirmDialog(
                        context,
                        title: 'Delete this worksheet?',
                        message:
                            'This removes ${ws.businessName} for FY ${ws.fy} and '
                            'all of its income, expenses and wages from the file. '
                            'A backup is made first.',
                      );
                      if (ok) {
                        try {
                          controller.deleteWorksheet(ws);
                          if (context.mounted) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              const SnackBar(
                                  content: Text('Worksheet deleted')),
                            );
                          }
                        } catch (error) {
                          if (context.mounted) {
                            ScaffoldMessenger.of(context).showSnackBar(
                              SnackBar(content: Text(error.toString())),
                            );
                          }
                        }
                      }
                    }
                  },
                  itemBuilder: (context) => [
                    const PopupMenuItem(
                      value: 'duplicate',
                      child: Text('Duplicate for next FY'),
                    ),
                    PopupMenuItem(
                      value: 'delete',
                      child: Text(
                        'Delete worksheet',
                        style: TextStyle(color: context.scheme.error),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

String abnLine(Worksheet ws) {
  final abn = ws.abn.trim();
  if (abn.isEmpty) return 'no ABN';
  return 'ABN ${formatAbn(abn)}${validAbn(abn) ? '' : ' (checksum not valid)'}';
}

void openNewWorksheetPage(BuildContext context, AppController controller) {
  Navigator.of(context).push(
    MaterialPageRoute(
      builder: (_) => WorksheetSetupPage(controller: controller),
    ),
  );
}

Future<void> _import(BuildContext context, AppController controller) async {
  try {
    final count = await pickAndImportQbs(context, controller);
    if (count != null && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content: Text(
                'Imported $count worksheet${count == 1 ? '' : 's'}')),
      );
    }
  } catch (error) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(error
              .toString()
              .replaceFirst('InvalidQbsException: ', '')
              .replaceFirst('Exception: ', '')),
          backgroundColor: Theme.of(context).colorScheme.error,
        ),
      );
    }
  }
}

Future<void> showDataFilesSheet(
  BuildContext context,
  AppController controller,
) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => AnimatedBuilder(
      animation: controller,
      builder: (ctx, _) {
        final files = controller.dataFiles();
        return SheetBody(
          children: [
            SheetHeader(
              'Data files',
              subtitle: 'Each .qbs file can hold many worksheets.',
            ),
            if (files.isEmpty)
              const EmptyState(
                icon: Icons.folder_open,
                title: 'No files yet',
                message: 'Create a BAS file or import one to get started.',
              ),
            for (final file in files)
              _DataFileTile(
                file: file,
                active: file.path == controller.activePath,
                controller: controller,
              ),
            const SizedBox(height: 10),
            FilledButton.icon(
              onPressed: () async {
                Navigator.of(ctx).pop();
                await _import(context, controller);
              },
              icon: const Icon(Icons.file_open_outlined, size: 19),
              label: const Text('Import a .qbs file'),
            ),
          ],
        );
      },
    ),
  );
}

class _DataFileTile extends StatelessWidget {
  final AppFile file;
  final bool active;
  final AppController controller;

  const _DataFileTile({
    required this.file,
    required this.active,
    required this.controller,
  });

  @override
  Widget build(BuildContext context) {
    final name = file.name;
    final size = (file.size / 1024).toStringAsFixed(0);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Material(
        color: active
            ? context.scheme.primary.withValues(alpha: context.isDark ? 0.2 : 0.1)
            : context.tint.sunken,
        borderRadius: BorderRadius.circular(14),
        child: InkWell(
          onTap: active
              ? null
              : () {
                  controller.openFile(file.path);
                  Navigator.of(context).pop();
                },
          borderRadius: BorderRadius.circular(14),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(13, 10, 4, 10),
            child: Row(
              children: [
                Icon(
                  active ? Icons.check_circle : Icons.insert_drive_file_outlined,
                  size: 20,
                  color: active
                      ? context.scheme.primary
                      : context.scheme.onSurfaceVariant,
                ),
                const SizedBox(width: 11),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        name,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: context.text.bodyMedium!.copyWith(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        '$size KB${active ? '  ·  open' : ''}',
                        style: context.text.bodySmall!.copyWith(fontSize: 11.5),
                      ),
                    ],
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.ios_share, size: 19),
                  onPressed: () => shareStoredFile(controller, file),
                  tooltip: 'Share a copy',
                ),
                PopupMenuButton<String>(
                  icon: const Icon(Icons.more_horiz, size: 20),
                  onSelected: (value) async {
                    if (value == 'delete') {
                      final ok = await showConfirmDialog(
                        context,
                        title: 'Delete this data file?',
                        message:
                            '$name will be removed from OpenAusBAS. If anything else '
                            'uses the file, it is not affected.',
                      );
                      if (ok) {
                        controller.deleteDataFile(file);
                        if (context.mounted) Navigator.of(context).pop();
                      }
                    }
                  },
                  itemBuilder: (context) => [
                    PopupMenuItem(
                      value: 'delete',
                      child: Text('Delete file',
                          style: TextStyle(color: context.scheme.error)),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

Future<void> showBackupsSheet(
  BuildContext context,
  AppController controller,
) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setState) {
        final files = controller.backups();
        return SheetBody(
          children: [
            SheetHeader(
              'Backups',
              subtitle:
                  'Made automatically before the first change to a file. Newest first.',
            ),
            if (files.isEmpty)
              const EmptyState(
                icon: Icons.history,
                title: 'No backups yet',
                message:
                    'One is written the first time you add, edit or delete something.',
              ),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: controller.hasWorksheet
                        ? () {
                            final path = controller.createBackupNow();
                            setState(() {});
                            ScaffoldMessenger.of(ctx).showSnackBar(
                              SnackBar(
                                  content: Text(
                                      'Backup written: ${path.split('/').last}')),
                            );
                          }
                        : null,
                    icon: const Icon(Icons.save_outlined, size: 18),
                    label: const Text('Back up now'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            for (final file in files)
              _BackupTile(
                file: file,
                controller: controller,
                onRestored: () {
                  setState(() {});
                  Navigator.of(ctx).pop();
                },
              ),
          ],
        );
      },
    ),
  );
}

class _BackupTile extends StatelessWidget {
  final AppFile file;
  final AppController controller;
  final VoidCallback onRestored;

  const _BackupTile({
    required this.file,
    required this.controller,
    required this.onRestored,
  });

  @override
  Widget build(BuildContext context) {
    final name = file.name;
    final modified = file.modified;
    final stamp =
        '${modified.day}/${modified.month}/${modified.year} '
        '${modified.hour.toString().padLeft(2, '0')}:'
        '${modified.minute.toString().padLeft(2, '0')}';
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.fromLTRB(13, 9, 4, 9),
      decoration: BoxDecoration(
        color: context.tint.sunken,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(
        children: [
          const Icon(Icons.history, size: 19),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  stamp,
                  style: context.text.bodySmall!.copyWith(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: context.scheme.onSurface,
                  ),
                ),
                Text(
                  '${(file.size / 1024).toStringAsFixed(0)} KB  ·  $name',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: context.text.bodySmall!.copyWith(fontSize: 10.2),
                ),
              ],
            ),
          ),
          IconButton(
            icon: const Icon(Icons.ios_share, size: 18),
            onPressed: () => shareStoredFile(controller, file),
            tooltip: 'Share backup',
          ),
          IconButton(
            icon: const Icon(Icons.restore, size: 18),
            onPressed: () async {
              final ok = await showConfirmDialog(
                context,
                title: 'Restore this backup?',
                message:
                    'The file will be replaced with the version from $stamp. '
                    'The current version is copied to backups first.',
                confirmLabel: 'Restore',
                destructive: false,
              );
              if (!ok) return;
              try {
                controller.restoreBackup(file);
                onRestored();
              } catch (error) {
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    SnackBar(content: Text(error.toString())),
                  );
                }
              }
            },
            tooltip: 'Restore',
          ),
        ],
      ),
    );
  }
}

Future<void> showDataHealthSheet(
  BuildContext context,
  AppController controller,
) async {
  await showBasSheet<void>(
    context,
    builder: (ctx) => AnimatedBuilder(
      animation: controller,
      builder: (ctx, _) {
        final ws = controller.worksheet;
        final warnings = controller.warnings;
        final check = controller.annualCheck;
        final superEstimate = controller.superEstimate;
        return SheetBody(
          children: [
            SheetHeader(
              'Data health',
              subtitle: ws == null ? null : 'FY ${ws.fy} · ${ws.businessName}',
            ),
            if (check != null)
              SectionCard(
                color: check.ok
                    ? context.tint.income
                    : context.tint.warningBg,
                child: Row(
                  children: [
                    Icon(
                      check.ok ? Icons.check_circle : Icons.report_problem,
                      color: check.ok ? context.tint.ok : context.tint.warningFg,
                      size: 22,
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        check.ok
                            ? 'Annual figures equal the sum of the four quarters.'
                            : 'Annual figures differ from the sum of quarters.',
                        style: context.text.bodyMedium!.copyWith(
                          fontSize: 13,
                          color: check.ok ? null : context.tint.warningFg,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            const SizedBox(height: 12),
            if (warnings.isEmpty)
              SectionCard(
                color: context.tint.income,
                child: Row(
                  children: [
                    Icon(Icons.done_all, color: context.tint.ok, size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'No missing dates, categories, employees or negative amounts.',
                        style: context.text.bodyMedium!.copyWith(fontSize: 13),
                      ),
                    ),
                  ],
                ),
              )
            else
              for (final warning in warnings)
                Container(
                  margin: const EdgeInsets.only(bottom: 7),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: context.tint.sunken,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.warning_amber_rounded,
                          size: 17, color: context.tint.warningFg),
                      const SizedBox(width: 9),
                      Expanded(
                        child: Text(warning,
                            style: context.text.bodySmall!
                                .copyWith(fontSize: 12.5)),
                      ),
                    ],
                  ),
                ),
            const SizedBox(height: 10),
            if (superEstimate != null && ws != null)
              SectionCard(
                color: context.tint.wages,
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Superannuation estimate',
                              style: context.text.titleMedium!
                                  .copyWith(fontSize: 13.5)),
                          const SizedBox(height: 2),
                          Text(
                            '${(superEstimate.rate * 100).toStringAsFixed(1)}% of total wages for FY ${ws.fy}',
                            style: context.text.bodySmall,
                          ),
                        ],
                      ),
                    ),
                    MoneyText(superEstimate.amount, size: 16),
                  ],
                ),
              ),
            const SizedBox(height: 12),
            TextButton.icon(
              onPressed: () {
                Navigator.of(ctx).pop();
                showBackupsSheet(context, controller);
              },
              icon: const Icon(Icons.history, size: 18),
              label: const Text('Open backups'),
            ),
          ],
        );
      },
    ),
  );
}
